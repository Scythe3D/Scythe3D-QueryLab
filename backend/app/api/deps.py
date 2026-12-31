from __future__ import annotations

from fastapi import Depends, HTTPException, Request

from app.core import ratelimit
from app.core.config import Settings
from app.db.metadata import MetadataStore
from app.services import auth as auth_service

SESSION_COOKIE = "ql_session"


def _metadata(request: Request) -> MetadataStore:
    return request.app.state.metadata


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def get_current_user(request: Request) -> dict:
    user = auth_service.get_session_user(_metadata(request), request.cookies.get(SESSION_COOKIE))
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return user


def get_optional_user(request: Request) -> dict | None:
    return auth_service.get_session_user(_metadata(request), request.cookies.get(SESSION_COOKIE))


def check_rate_limit(scope: str, key: str, limit: int, window_seconds: float) -> None:
    """Raise 429 when ``key`` exceeds ``limit`` hits within ``window_seconds``."""
    if limit <= 0:
        return
    retry = ratelimit.limiter.retry_after(f"{scope}:{key}", limit, window_seconds)
    if retry is not None:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Try again later.",
            headers={"Retry-After": str(int(retry) + 1)},
        )
