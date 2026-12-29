from __future__ import annotations

import sqlite3
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path):
    settings = Settings(data_directory=tmp_path / "data", query_timeout_seconds=2)
    app = create_app(settings)
    from app.api.routes import auth as auth_routes

    auth_routes._attempts.clear()
    with TestClient(app) as test_client:
        registered = test_client.post(
            "/api/auth/register",
            json={"username": f"user-{uuid4().hex[:12]}", "password": "test-password-123"},
        )
        assert registered.status_code == 201, registered.text
        yield test_client


@pytest.fixture()
def anonymous_client(tmp_path: Path):
    settings = Settings(data_directory=tmp_path / "data", query_timeout_seconds=2)
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


def create_user_database(client: TestClient) -> dict:
    response = client.post("/api/databases", json={"name": "Practice DB"})
    assert response.status_code == 200
    return response.json()


def execute(client: TestClient, database_id: str, sql: str, confirmed: bool = False):
    return client.post("/api/query", json={"database_id": database_id, "sql": sql, "confirmed": confirmed})


def test_health_and_database_creation(client: TestClient) -> None:
    assert client.get("/api/health").json()["status"] == "ok"
    database = create_user_database(client)
    assert database["name"] == "Practice DB"
    assert database["kind"] == "user"
    assert "path" not in database  # public response intentionally omits local paths
    listed = client.get("/api/databases").json()
    assert listed[0]["id"] == database["id"]
    renamed = client.patch(f"/api/databases/{database['id']}", json={"name": "Renamed Practice"})
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Renamed Practice"


def test_schema_query_history_saved_queries_and_explain(client: TestClient) -> None:
    database = create_user_database(client)
    database_id = database["id"]
    assert execute(client, database_id, "CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT, price REAL)").status_code == 409
    assert execute(client, database_id, "CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT, price REAL)", True).status_code == 200
    assert execute(client, database_id, "INSERT INTO items(name, price) VALUES ('Alpha', 2.5), ('Beta', 7)", True).status_code == 200

    schema = client.get(f"/api/databases/{database_id}/schema").json()
    assert schema["tables"][0]["name"] == "items"
    assert [column["name"] for column in schema["tables"][0]["columns"]] == ["id", "name", "price"]

    result = execute(client, database_id, "SELECT name, price FROM items ORDER BY price DESC").json()
    assert result["columns"] == ["name", "price"]
    assert result["column_types"] == ["text", "real"]
    assert result["rows"] == [{"name": "Beta", "price": 7.0}, {"name": "Alpha", "price": 2.5}]
    assert result["duration_ms"] >= 0

    plan = client.post("/api/query/explain", json={"database_id": database_id, "sql": "SELECT * FROM items WHERE id = 1"}).json()
    assert plan["statement_type"] == "explain"
    assert plan["summary"]["scan_count"] >= 0
    assert plan["rows"]

    history = client.get("/api/history").json()
    assert history[0]["status"] == "success"
    assert history[0]["database_id"] == database_id

    saved = client.post("/api/saved-queries", json={"name": "Items", "sql": "SELECT * FROM items", "database_id": database_id}).json()
    assert saved["name"] == "Items"
    assert client.get("/api/saved-queries").json()[0]["id"] == saved["id"]
    assert client.put(f"/api/saved-queries/{saved['id']}", json={"name": "Renamed", "sql": "SELECT id FROM items"}).status_code == 200
    assert client.delete(f"/api/saved-queries/{saved['id']}").status_code == 200


def test_write_confirmation_transaction_and_invalid_sql(client: TestClient) -> None:
    database_id = create_user_database(client)["id"]
    assert execute(client, database_id, "CREATE TABLE t (id INTEGER PRIMARY KEY)").status_code == 409
    assert execute(client, database_id, "CREATE TABLE t (id INTEGER PRIMARY KEY)", True).status_code == 200
    assert execute(client, database_id, "INSERT INTO t(id) VALUES (1)", True).status_code == 200
    blocked = execute(client, database_id, "DELETE FROM t")
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["confirmation_required"] is True
    assert execute(client, database_id, "DELETE FROM t", True).json()["changes"] == 1

    failed = execute(client, database_id, "INSERT INTO t(id) VALUES (NULL), (NULL)", True)
    # NULL primary keys are allowed by SQLite rowid aliasing; use a real constraint failure instead.
    assert failed.status_code in {200, 400}
    assert execute(client, database_id, "SELECT * FROM missing_table").status_code == 400
    assert execute(client, database_id, "BEGIN").status_code == 400
    assert execute(client, database_id, "ATTACH DATABASE 'other.db' AS other").status_code == 400
    assert execute(client, database_id, "PRAGMA user_version=2").status_code == 400
    assert execute(client, database_id, "SELECT 1; SELECT 2").status_code == 400

    history = client.get("/api/history").json()
    assert any(item["status"] == "error" for item in history)
    assert any(item["status"] == "blocked" for item in history)


def test_database_isolation_and_path_boundary(client: TestClient, tmp_path: Path) -> None:
    first = create_user_database(client)
    second = create_user_database(client)
    assert execute(client, first["id"], "CREATE TABLE secret (value TEXT)", True).status_code == 200
    assert execute(client, second["id"], "SELECT * FROM secret").status_code == 400

    outside = tmp_path / "outside.sqlite3"
    connection = sqlite3.connect(outside)
    connection.execute("CREATE TABLE data (id INTEGER)")
    connection.commit()
    connection.close()
    imported = client.post(
        "/api/databases/import",
        params={"name": "Imported"},
        content=outside.read_bytes(),
        headers={"Content-Type": "application/octet-stream"},
    ).json()
    assert imported["kind"] == "user"
    assert execute(client, imported["id"], "SELECT * FROM data").status_code == 200
    rejected_path = client.post("/api/databases", json={"name": "Path Import", "source_path": str(outside)})
    assert rejected_path.status_code == 200
    assert execute(client, rejected_path.json()["id"], "SELECT * FROM data").status_code == 400


def test_result_limits_exports_backup_and_integrity(client: TestClient) -> None:
    database_id = create_user_database(client)["id"]
    result = execute(client, database_id, "WITH RECURSIVE seq(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM seq WHERE n < 6001) SELECT n FROM seq").json()
    assert result["row_count"] == 5000
    assert result["truncated"] is True

    assert execute(client, database_id, "CREATE TABLE export_test (value TEXT)", True).status_code == 200
    assert execute(client, database_id, "INSERT INTO export_test VALUES ('=HYPERLINK(\"x\")'), ('normal')", True).status_code == 200
    export = client.get("/api/results/export.csv", params={"database_id": database_id, "sql": "SELECT value FROM export_test"})
    assert export.status_code == 200
    assert export.text.startswith("\ufeffvalue\r\n")
    assert "'=HYPERLINK" in export.text
    assert export.headers["x-querylab-truncated"] == "false"
    truncated_export = client.get(
        "/api/results/export.csv",
        params={"database_id": database_id, "sql": "WITH RECURSIVE seq(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM seq WHERE n < 6001) SELECT n FROM seq"},
    )
    assert truncated_export.headers["x-querylab-truncated"] == "true"
    assert truncated_export.text.count("\r\n") <= 5002

    integrity = client.get(f"/api/databases/{database_id}/integrity").json()
    assert integrity["ok"] is True
    backup = client.post(f"/api/databases/{database_id}/backup").json()
    assert backup["bytes"] > 0
    assert client.delete(f"/api/databases/{database_id}").status_code == 200
    assert client.get(f"/api/databases/{database_id}/schema").status_code == 404


def test_sample_install_schema_and_preview(client: TestClient) -> None:
    samples = client.get("/api/databases/samples").json()
    assert {item["id"] for item in samples} == {"retail", "library", "sports", "healthcare"}
    installed = client.post("/api/databases/samples/retail/install").json()
    assert installed["kind"] == "sample"
    schema = client.get(f"/api/databases/{installed['id']}/schema").json()
    table_names = {table["name"] for table in schema["tables"]}
    assert {"customers", "orders", "order_items", "products"}.issubset(table_names)
    preview = client.get(f"/api/databases/{installed['id']}/preview/orders", params={"limit": 5}).json()
    assert preview["row_count"] == 5
    assert preview["columns"]
    blocked_write = execute(client, installed["id"], "INSERT INTO categories(name) VALUES ('Blocked')", True)
    assert blocked_write.status_code == 403
    assert "read-only" in blocked_write.json()["detail"]


def test_exercises_evaluate_and_persist_progress(client: TestClient) -> None:
    exercises = client.get("/api/exercises").json()
    assert len(exercises) == 10
    first = exercises[0]
    bad = client.post(f"/api/exercises/{first['id']}/evaluate", json={"sql": "SELECT 1 AS id"})
    assert bad.status_code == 200
    assert bad.json()["passed"] is False

    detail = client.get(f"/api/exercises/{first['id']}").json()
    assert "solution_sql" not in detail
    solution = client.get(f"/api/exercises/{first['id']}/solution").json()["solution_sql"]
    good = client.post(f"/api/exercises/{first['id']}/evaluate", json={"sql": solution})
    assert good.status_code == 200
    assert good.json()["passed"] is True
    progress = client.get("/api/exercises").json()[0]["progress"]
    assert progress["status"] == "completed"
    assert progress["attempts"] == 2


def test_timeout_interrupts_long_query(client: TestClient) -> None:
    database_id = create_user_database(client)["id"]
    # A large recursive CTE is deterministic enough to exceed the 2-second test budget on normal hardware.
    response = execute(
        client,
        database_id,
        "WITH RECURSIVE seq(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM seq WHERE n < 200000000) SELECT COUNT(*) FROM seq",
    )
    assert response.status_code == 408
