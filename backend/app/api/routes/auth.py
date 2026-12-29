from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from app.api.deps import SESSION_COOKIE, get_current_user
from app.core.config import Settings
from app.core.errors import QueryLabError
from app.db.metadata import MetadataStore
from app.services import auth as auth_service

router = APIRouter()

_RATE_LIMIT = 10
_RATE_WINDOW_SECONDS = 300
_attempts: dict[str, deque[float]] = defaultdict(deque)


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=128)


def _metadata(request: Request) -> MetadataStore:
    return request.app.state.metadata


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def _rate_limit(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    attempts = _attempts[ip]
    while attempts and now - attempts[0] > _RATE_WINDOW_SECONDS:
        attempts.popleft()
    if len(attempts) >= _RATE_LIMIT:
        raise HTTPException(status_code=429, detail="Too many attempts. Try again later.")
    attempts.append(now)


def _set_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=settings.session_ttl_days * 24 * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


@router.post("/api/auth/register", status_code=201)
def register(payload: Credentials, request: Request, response: Response) -> dict:
    _rate_limit(request)
    try:
        user = auth_service.register(_metadata(request), payload.username, payload.password)
    except QueryLabError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from error
    token = auth_service.create_session(_metadata(request), user["id"], _settings(request))
    _set_cookie(response, token, _settings(request))
    return user


@router.post("/api/auth/login")
def login(payload: Credentials, request: Request, response: Response) -> dict:
    _rate_limit(request)
    try:
        user = auth_service.login(_metadata(request), payload.username, payload.password)
    except QueryLabError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from error
    token = auth_service.create_session(_metadata(request), user["id"], _settings(request))
    _set_cookie(response, token, _settings(request))
    return user


@router.post("/api/auth/demo", status_code=201)
def demo(request: Request, response: Response) -> dict:
    _rate_limit(request)
    user = auth_service.demo(_metadata(request))
    token = auth_service.create_session(_metadata(request), user["id"], _settings(request))
    _set_cookie(response, token, _settings(request))
    return user


@router.post("/api/auth/logout", status_code=204)
def logout(request: Request) -> Response:
    auth_service.delete_session(_metadata(request), request.cookies.get(SESSION_COOKIE))
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@router.get("/api/auth/me")
def me(user: dict = Depends(get_current_user)) -> dict:
    return {"id": user["id"], "username": user["username"], "is_guest": bool(user["is_guest"])}
