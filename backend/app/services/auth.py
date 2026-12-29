from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from app.core.config import Settings
from app.core.errors import QueryLabError
from app.db.metadata import MetadataStore, new_id, utc_now

_PBKDF2_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), _PBKDF2_ITERATIONS)
    return f"pbkdf2${_PBKDF2_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iterations, salt, expected = stored.split("$", 3)
        if scheme != "pbkdf2":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt), int(iterations)
        )
        return hmac.compare_digest(digest.hex(), expected)
    except (ValueError, TypeError):
        return False


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _user_out(user: dict[str, Any]) -> dict[str, Any]:
    return {"id": user["id"], "username": user["username"], "is_guest": bool(user["is_guest"])}


def register(metadata: MetadataStore, username: str, password: str) -> dict[str, Any]:
    if metadata.get_user_by_username(username) is not None:
        raise QueryLabError(409, "Username is already taken.")
    user = metadata.create_user(
        user_id=new_id(), username=username, password_hash=hash_password(password)
    )
    _claim_legacy(metadata, user["id"])
    return _user_out(user)


def login(metadata: MetadataStore, username: str, password: str) -> dict[str, Any]:
    record = metadata.get_user_by_username(username)
    if record is None or not verify_password(password, record["password_hash"]):
        raise QueryLabError(401, "Invalid username or password.")
    _claim_legacy(metadata, record["id"])
    return _user_out(record)


def demo(metadata: MetadataStore) -> dict[str, Any]:
    username = f"guest-{secrets.token_hex(6)}"
    user = metadata.create_user(
        user_id=new_id(),
        username=username,
        password_hash=hash_password(secrets.token_urlsafe(24)),
        is_guest=True,
    )
    return _user_out(user)


def _claim_legacy(metadata: MetadataStore, user_id: str) -> None:
    if metadata.first_user_id() == user_id:
        metadata.claim_unowned_databases(user_id)


def create_session(metadata: MetadataStore, user_id: str, settings: Settings) -> str:
    token = secrets.token_urlsafe(32)
    expires = (datetime.now(timezone.utc) + timedelta(days=settings.session_ttl_days)).isoformat(timespec="seconds")
    metadata.create_session(token_hash=_hash_token(token), user_id=user_id, expires_at=expires)
    return token


def get_session_user(metadata: MetadataStore, token: str | None) -> dict[str, Any] | None:
    if not token:
        return None
    return metadata.get_session_user(_hash_token(token), utc_now())


def delete_session(metadata: MetadataStore, token: str | None) -> None:
    if token:
        metadata.delete_session(_hash_token(token))
