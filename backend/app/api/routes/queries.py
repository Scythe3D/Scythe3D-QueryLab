from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import get_current_user

router = APIRouter()


def _owner(user: dict = Depends(get_current_user)) -> str:
    return user["id"]


@router.get("/api/saved-queries")
def list_saved(request: Request, owner_id: str = Depends(_owner), search: str = "", database_id: str | None = None) -> list[dict]:
    return request.app.state.metadata.list_saved_queries(search=search, database_id=database_id, owner_id=owner_id)


@router.post("/api/saved-queries")
def save_query(payload: dict, request: Request, owner_id: str = Depends(_owner)) -> dict:
    return request.app.state.metadata.save_query(payload, owner_id=owner_id)


@router.put("/api/saved-queries/{query_id}")
def update_saved(query_id: str, payload: dict, request: Request, owner_id: str = Depends(_owner)) -> dict:
    payload = {**payload, "id": query_id}
    return request.app.state.metadata.save_query(payload, owner_id=owner_id)


@router.delete("/api/saved-queries/{query_id}")
def delete_saved(query_id: str, request: Request, owner_id: str = Depends(_owner)) -> dict:
    request.app.state.metadata.delete_saved_query(query_id, owner_id=owner_id)
    return {"deleted": True}


@router.get("/api/history")
def history(request: Request, owner_id: str = Depends(_owner), limit: int = Query(default=100, ge=1, le=500), database_id: str | None = None) -> list[dict]:
    return request.app.state.metadata.list_history(limit=limit, database_id=database_id, owner_id=owner_id)


@router.delete("/api/history")
def clear_history(request: Request, owner_id: str = Depends(_owner), database_id: str | None = None) -> dict:
    deleted = request.app.state.metadata.clear_history(database_id, owner_id=owner_id)
    return {"deleted": deleted}
