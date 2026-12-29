from __future__ import annotations

from fastapi import Depends, HTTPException, Request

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
