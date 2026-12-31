from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.api.deps import check_rate_limit, get_current_user
from app.core.errors import QueryLabError
from app.db.metadata import new_id
from app.services.executor import SqliteExecutor

router = APIRouter()


class ExecuteRequest(BaseModel):
    database_id: str = Field(min_length=1, max_length=100)
    sql: str = Field(min_length=1, max_length=100_000)
    confirmed: bool = False


class DatabaseCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class DatabaseRenameRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)


def _databases(request: Request):
    return request.app.state.database_service


def _executor(request: Request) -> SqliteExecutor:
    return request.app.state.executor


def _settings(request: Request):
    return request.app.state.settings


def _owner(user: dict = Depends(get_current_user)) -> str:
    return user["id"]


@router.get("/api/databases")
def list_databases(request: Request, owner_id: str = Depends(_owner)) -> list[dict]:
    return _databases(request).list_databases(owner_id=owner_id)


@router.get("/api/databases/samples")
def list_samples(request: Request, owner_id: str = Depends(_owner)) -> list[dict]:
    return _databases(request).sample_catalog()


@router.post("/api/databases")
def create_database(payload: DatabaseCreateRequest, request: Request, owner_id: str = Depends(_owner)) -> dict:
    settings = _settings(request)
    check_rate_limit("database", owner_id, settings.database_rate_limit_per_hour, 3600)
    return _databases(request).create_database(payload.name, owner_id=owner_id)


@router.post("/api/databases/import")
async def import_database(request: Request, name: str, owner_id: str = Depends(_owner)) -> dict:
    settings = _settings(request)
    service = _databases(request)
    check_rate_limit("database", owner_id, settings.database_rate_limit_per_hour, 3600)
    temp_dir = settings.data_directory / "temp"
    temp_dir.mkdir(parents=True, exist_ok=True)
    temp_path = temp_dir / f"{new_id()}.upload"
    max_bytes = settings.max_import_size_bytes
    size = 0
    try:
        with temp_path.open("wb") as output:
            async for chunk in request.stream():
                size += len(chunk)
                if size > max_bytes:
                    raise QueryLabError(413, f"Imported SQLite files are limited to {max_bytes:,} bytes.")
                output.write(chunk)
        return service.create_database(name, str(temp_path), owner_id=owner_id)
    finally:
        temp_path.unlink(missing_ok=True)


@router.patch("/api/databases/{database_id}")
def rename_database(database_id: str, payload: DatabaseRenameRequest, request: Request, owner_id: str = Depends(_owner)) -> dict:
    return _databases(request).rename_database(database_id, payload.name, owner_id=owner_id)


@router.post("/api/databases/samples/{sample_key}/install")
def install_sample(sample_key: str, request: Request, owner_id: str = Depends(_owner)) -> dict:
    return _databases(request).install_sample(sample_key)


@router.delete("/api/databases/{database_id}")
def delete_database(database_id: str, request: Request, owner_id: str = Depends(_owner)) -> dict:
    _databases(request).delete_database(database_id, owner_id=owner_id)
    return {"deleted": True}


@router.get("/api/databases/{database_id}/schema")
def schema(database_id: str, request: Request, owner_id: str = Depends(_owner)) -> dict:
    return _databases(request).schema(database_id, owner_id=owner_id)


@router.get("/api/databases/{database_id}/preview/{table_name}")
def preview(database_id: str, table_name: str, request: Request, owner_id: str = Depends(_owner), limit: int = Query(default=100, ge=1, le=500)) -> dict:
    return _databases(request).preview(database_id, table_name, limit, owner_id=owner_id)


@router.get("/api/databases/{database_id}/integrity")
def integrity(database_id: str, request: Request, owner_id: str = Depends(_owner)) -> dict:
    return _databases(request).integrity_check(database_id, owner_id=owner_id)


@router.post("/api/databases/{database_id}/backup")
def backup(database_id: str, request: Request, owner_id: str = Depends(_owner)) -> dict:
    return _databases(request).backup(database_id, owner_id=owner_id)


@router.post("/api/query")
def execute_query(payload: ExecuteRequest, request: Request, owner_id: str = Depends(_owner)) -> dict:
    settings = _settings(request)
    check_rate_limit("query", owner_id, settings.query_rate_limit_per_hour, 3600)
    service = _databases(request)
    executor = _executor(request)
    record = service.get_record(payload.database_id, owner_id=owner_id)
    path = service.get_path(payload.database_id, owner_id=owner_id)
    try:
        result = executor.execute(
            path,
            payload.sql,
            confirmed=payload.confirmed,
            read_only=record["kind"] != "user",
            max_sql_chars=settings.max_sql_chars,
        )
    except QueryLabError as error:
        status = "blocked" if isinstance(error.detail, dict) and error.detail.get("confirmation_required") else "error"
        request.app.state.metadata.record_history(
            database_id=record["id"],
            database_name=record["name"],
            sql=payload.sql,
            status=status,
            duration_ms=error.detail.get("duration_ms", 0) if isinstance(error.detail, dict) else 0,
            row_count=0,
            message=str(error.detail.get("message", error.detail)) if isinstance(error.detail, dict) else str(error.detail),
            owner_id=owner_id,
        )
        raise
    request.app.state.metadata.record_history(
        database_id=record["id"],
        database_name=record["name"],
        sql=payload.sql,
        status="success",
        duration_ms=result["duration_ms"],
        row_count=result["row_count"] if result["statement_type"] == "query" else result["changes"],
        owner_id=owner_id,
    )
    result["database"] = {"id": record["id"], "name": record["name"], "kind": record["kind"]}
    return result


@router.post("/api/query/explain")
def explain_query(payload: ExecuteRequest, request: Request, owner_id: str = Depends(_owner)) -> dict:
    settings = _settings(request)
    check_rate_limit("query", owner_id, settings.query_rate_limit_per_hour, 3600)
    service = _databases(request)
    record = service.get_record(payload.database_id, owner_id=owner_id)
    path = service.get_path(payload.database_id, owner_id=owner_id)
    result = _executor(request).execute(
        path,
        payload.sql,
        confirmed=False,
        explain=True,
        read_only=record["kind"] != "user",
        max_sql_chars=settings.max_sql_chars,
    )
    return {**result, "summary": _executor(request).plan_summary(result["rows"])}


@router.get("/api/results/export.csv")
def export_csv(request: Request, database_id: str, sql: str, owner_id: str = Depends(_owner)) -> Response:
    settings = _settings(request)
    check_rate_limit("query", owner_id, settings.query_rate_limit_per_hour, 3600)
    service = _databases(request)
    path = service.get_path(database_id, owner_id=owner_id)
    record = service.get_record(database_id, owner_id=owner_id)
    csv_text, result, truncated = _executor(request).export_csv(
        path,
        sql,
        max_sql_chars=settings.max_sql_chars,
        read_only=record["kind"] != "user",
    )
    request.app.state.metadata.record_history(
        database_id=record["id"],
        database_name=record["name"],
        sql=sql,
        status="export",
        duration_ms=result["duration_ms"],
        row_count=result["row_count"],
        message="CSV export requested.",
        owner_id=owner_id,
    )
    filename = f"{record['name'].replace(' ', '-').lower()}-results.csv"
    return Response(
        csv_text,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-QueryLab-Truncated": str(truncated).lower(),
        },
    )
