from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _app_client(tmp_path: Path, register: bool = True) -> TestClient:
    settings = Settings(data_directory=tmp_path / "data", query_timeout_seconds=2)
    from app.api.routes import auth as auth_routes

    auth_routes._attempts.clear()
    test_client = TestClient(create_app(settings))
    if register:
        response = test_client.post(
            "/api/auth/register",
            json={"username": f"user-{uuid4().hex[:12]}", "password": "test-password-123"},
        )
        assert response.status_code == 201, response.text
    return test_client


def test_auth_flow_and_demo(tmp_path: Path) -> None:
    client = _app_client(tmp_path, register=False)
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/databases").status_code == 401
    assert client.post("/api/query", json={"database_id": "x", "sql": "SELECT 1"}).status_code == 401

    demo = client.post("/api/auth/demo")
    assert demo.status_code == 201
    assert demo.json()["is_guest"] is True
    assert client.get("/api/databases").status_code == 200

    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401

    username = f"login-{uuid4().hex[:12]}"
    client.post("/api/auth/register", json={"username": username, "password": "test-password-123"})
    client.post("/api/auth/logout")
    bad = client.post("/api/auth/login", json={"username": username, "password": "wrong-password"})
    assert bad.status_code == 401
    good = client.post("/api/auth/login", json={"username": username, "password": "test-password-123"})
    assert good.status_code == 200


def test_users_cannot_access_each_others_databases_and_queries(tmp_path: Path) -> None:
    settings = Settings(data_directory=tmp_path / "data", query_timeout_seconds=2)
    app = create_app(settings)
    from app.api.routes import auth as auth_routes

    auth_routes._attempts.clear()

    owner = TestClient(app)
    owner.post("/api/auth/register", json={"username": f"owner-{uuid4().hex[:8]}", "password": "test-password-123"})
    intruder = TestClient(app)
    intruder.post("/api/auth/register", json={"username": f"other-{uuid4().hex[:8]}", "password": "test-password-123"})

    database = owner.post("/api/databases", json={"name": "Private DB"}).json()
    database_id = database["id"]
    owner.post(
        "/api/query",
        json={"database_id": database_id, "sql": "CREATE TABLE secrets (v TEXT)", "confirmed": True},
    )
    owner.post("/api/saved-queries", json={"name": "Mine", "sql": "SELECT 1", "database_id": database_id})
    owner.post("/api/query", json={"database_id": database_id, "sql": "SELECT * FROM secrets"})

    assert [d["id"] for d in owner.get("/api/databases").json()] == [database_id]
    assert intruder.get("/api/databases").json() == []
    assert intruder.get("/api/saved-queries").json() == []
    assert intruder.get("/api/history").json() == []

    for path in (
        f"/api/databases/{database_id}/schema",
        f"/api/databases/{database_id}/integrity",
        f"/api/databases/{database_id}/preview/secrets",
    ):
        assert intruder.get(path).status_code == 404, path

    assert intruder.delete(f"/api/databases/{database_id}").status_code == 404
    assert intruder.patch(f"/api/databases/{database_id}", json={"name": "hijack"}).status_code == 404
    assert intruder.post(f"/api/databases/{database_id}/backup").status_code == 404

    # Query execution must not reach another user's database file.
    denied = intruder.post(
        "/api/query",
        json={"database_id": database_id, "sql": "SELECT * FROM secrets", "confirmed": True},
    )
    assert denied.status_code == 404
    assert intruder.post(
        "/api/query/explain",
        json={"database_id": database_id, "sql": "SELECT * FROM secrets"},
    ).status_code == 404
    assert intruder.get(
        "/api/results/export.csv",
        params={"database_id": database_id, "sql": "SELECT * FROM secrets"},
    ).status_code == 404

    # Exercise progress is per-user.
    first_exercise = intruder.get("/api/exercises").json()[0]
    intruder.post(
        f"/api/exercises/{first_exercise['id']}/evaluate",
        json={"sql": "SELECT 1 AS id"},
    )
    assert owner.get("/api/exercises").json()[0]["progress"]["attempts"] == 0
    assert intruder.get("/api/exercises").json()[0]["progress"]["attempts"] == 1
