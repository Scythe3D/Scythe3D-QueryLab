from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from app.api.routes import auth, databases, exercises, health, queries
from app.core.config import Settings, get_settings
from app.core.errors import QueryLabError
from app.core.middleware import RequestIDMiddleware, SecurityHeadersMiddleware
from app.db.metadata import MetadataStore
from app.services.databases import DatabaseService
from app.services.executor import SqliteExecutor
from app.services.exercises import ExerciseService


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    settings.data_directory.mkdir(parents=True, exist_ok=True)
    metadata = MetadataStore(settings.data_directory / "app.sqlite3", history_limit=settings.history_limit)
    executor = SqliteExecutor(
        max_result_rows=settings.max_result_rows,
        max_result_bytes=settings.max_result_bytes,
        timeout_seconds=settings.query_timeout_seconds,
    )
    database_service = DatabaseService(settings, metadata, executor)
    exercise_service = ExerciseService(database_service, executor, settings.max_sql_chars)
    origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logging.getLogger("querylab").info("QueryLab backend started")
        yield

    app = FastAPI(title="QueryLab API", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.metadata = metadata
    app.state.executor = executor
    app.state.database_service = database_service
    app.state.exercise_service = exercise_service

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept", "X-Request-ID"],
    )
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestIDMiddleware)

    @app.exception_handler(QueryLabError)
    async def querylab_error_handler(_: Request, error: QueryLabError):
        return JSONResponse(status_code=error.status_code, content={"detail": error.detail})

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, error: Exception):
        logging.getLogger("querylab").exception("Unhandled error on %s", request.url.path)
        return JSONResponse(status_code=500, content={"detail": "An unexpected QueryLab error occurred."})

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(databases.router)
    app.include_router(queries.router)
    app.include_router(exercises.router)

    frontend_dist = settings.frontend_dist
    if frontend_dist.is_dir() and (frontend_dist / "index.html").is_file():
        dist_root = frontend_dist.resolve()

        @app.get("/{full_path:path}", include_in_schema=False, response_model=None)
        async def spa_fallback(full_path: str):
            if full_path == "api" or full_path.startswith("api/"):
                return JSONResponse(status_code=404, content={"detail": "Not found."})
            candidate = (dist_root / full_path).resolve()
            if full_path and candidate.is_file() and candidate.is_relative_to(dist_root):
                return FileResponse(candidate)
            return FileResponse(dist_root / "index.html")

    return app


app = create_app()
