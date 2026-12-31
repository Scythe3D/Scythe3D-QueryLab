"""Adversarial tests for the QueryLab SQLite sandbox.

Every test runs against throwaway databases in tmp_path. The goal is to
prove the existing authorizer, prefix blocklist, confirmation flow,
read-only enforcement, timeouts, and path boundaries hold — and to document
any genuine gaps found.
"""

from __future__ import annotations

import os
import sqlite3
import time
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core import ratelimit
from app.core.config import Settings
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path):
    settings = Settings(data_directory=tmp_path / "data", query_timeout_seconds=2)
    ratelimit.limiter.reset()
    app = create_app(settings)
    with TestClient(app) as test_client:
        registered = test_client.post(
            "/api/auth/register",
            json={"username": f"sec-{uuid4().hex[:12]}", "password": "test-password-123"},
        )
        assert registered.status_code == 201, registered.text
        yield test_client


@pytest.fixture()
def anonymous_client(tmp_path: Path):
    settings = Settings(data_directory=tmp_path / "data", query_timeout_seconds=2)
    ratelimit.limiter.reset()
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


def create_db(client: TestClient) -> str:
    response = client.post("/api/databases", json={"name": "SecDB"})
    assert response.status_code == 200, response.text
    return response.json()["id"]


def query(client: TestClient, database_id: str, sql: str, confirmed: bool = False):
    return client.post("/api/query", json={"database_id": database_id, "sql": sql, "confirmed": confirmed})


class TestBlockedStatements:
    """Prefix blocklist and authorizer must reject escape hatches."""

    @pytest.mark.parametrize("sql", [
        "ATTACH DATABASE 'other.db' AS other",
        "attach database ':memory:' as m",
        "  -- sneaky comment\nATTACH DATABASE 'x.db' AS x",
        "/* block */ ATTACH DATABASE 'x.db' AS x",
        "DETACH DATABASE main",
        "PRAGMA user_version=2",
        "pragma table_info(items)",
        "VACUUM",
        "VACUUM INTO '/tmp/evil.db'",
        "LOAD_EXTENSION('evil')",
        "LOAD evil",
        # Bare `REINDEX` never invokes the SQLite authorizer, so it is blocked
        # at the statement level alongside the other unsafe prefixes.
        "REINDEX",
        "reindex",
        "  -- sneaky\nREINDEX",
        "REINDEX my_index",
    ])
    def test_blocked_prefixes(self, client, sql):
        database_id = create_db(client)
        response = query(client, database_id, sql, confirmed=True)
        assert response.status_code == 400, (sql, response.text)

    @pytest.mark.parametrize("sql", [
        "BEGIN",
        "begin immediate",
        "COMMIT",
        "ROLLBACK",
        "END",
        "SAVEPOINT sp",
        "RELEASE sp",
    ])
    def test_transaction_control_blocked(self, client, sql):
        database_id = create_db(client)
        assert query(client, database_id, sql).status_code == 400

    @pytest.mark.parametrize("sql", [
        "SELECT 1; SELECT 2",
        "SELECT 1; DROP TABLE t",
        "CREATE TABLE a(x); CREATE TABLE b(y)",
        "SELECT load_extension('evil')",
    ])
    def test_multi_statement_and_extension_function(self, client, sql):
        database_id = create_db(client)
        response = query(client, database_id, sql, confirmed=True)
        assert response.status_code in {400, 403}, (sql, response.status_code, response.text)

    def test_attach_via_authorizer_even_if_prefix_evaded(self, client):
        """Even a statement that slips past the prefix check hits SQLITE_ATTACH denial."""
        database_id = create_db(client)
        # CTE-wrapped or exotic spellings still resolve to ATTACH at the authorizer layer.
        response = query(client, database_id, "WITH x AS (SELECT 1) ATTACH DATABASE 'e.db' AS e", confirmed=True)
        assert response.status_code == 400


class TestWriteConfirmation:
    def _setup_table(self, client) -> str:
        database_id = create_db(client)
        assert query(client, database_id, "CREATE TABLE t (id INTEGER PRIMARY KEY, v TEXT)", True).status_code == 200
        return database_id

    @pytest.mark.parametrize("sql", [
        "INSERT INTO t(v) VALUES ('a')",
        "UPDATE t SET v='b'",
        "DELETE FROM t",
        "DROP TABLE t",
        "ALTER TABLE t ADD COLUMN x INTEGER",
        "CREATE INDEX idx_v ON t(v)",
    ])
    def test_writes_require_confirmation(self, client, sql):
        database_id = self._setup_table(client)
        response = query(client, database_id, sql)
        assert response.status_code == 409, (sql, response.text)
        assert response.json()["detail"]["confirmation_required"] is True

    def test_confirmed_write_executes(self, client):
        database_id = self._setup_table(client)
        ok = query(client, database_id, "INSERT INTO t(v) VALUES ('a'), ('b')", True)
        assert ok.status_code == 200
        assert ok.json()["changes"] == 2
        rows = query(client, database_id, "SELECT COUNT(*) AS n FROM t").json()["rows"]
        assert rows[0]["n"] == 2

    def test_failed_confirmed_write_rolls_back(self, client):
        database_id = self._setup_table(client)
        assert query(client, database_id, "CREATE TABLE u (id INTEGER PRIMARY KEY, v TEXT NOT NULL)", True).status_code == 200
        # Second row violates NOT NULL; the whole statement must roll back.
        bad = query(client, database_id, "INSERT INTO u(id, v) VALUES (1, 'ok'), (2, NULL)", True)
        assert bad.status_code == 400
        count = query(client, database_id, "SELECT COUNT(*) AS n FROM u").json()["rows"][0]["n"]
        assert count == 0

    def test_read_only_databases_reject_writes(self, client):
        installed = client.post("/api/databases/samples/retail/install").json()
        database_id = installed["id"]
        for sql in (
            "INSERT INTO categories(name) VALUES ('x')",
            "CREATE TEMP TABLE tmp (a)",
            "DROP TABLE categories",
            "CREATE TABLE sneaky (a)",
        ):
            response = query(client, database_id, sql, confirmed=True)
            assert response.status_code == 403, (sql, response.status_code, response.text)
        # Reads still work.
        assert query(client, database_id, "SELECT COUNT(*) AS n FROM categories").status_code == 200


class TestResourceExhaustion:
    def test_timeout_interrupts_runaway_query(self, client):
        database_id = create_db(client)
        response = query(
            client,
            database_id,
            "WITH RECURSIVE seq(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM seq WHERE n < 500000000) SELECT COUNT(*) FROM seq",
        )
        assert response.status_code == 408

    def test_result_row_cap(self, client):
        database_id = create_db(client)
        result = query(
            client,
            database_id,
            "WITH RECURSIVE seq(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM seq WHERE n < 6001) SELECT n FROM seq",
        ).json()
        assert result["row_count"] == 5000
        assert result["truncated"] is True

    def test_sql_length_cap(self, client):
        database_id = create_db(client)
        response = query(client, database_id, "SELECT '" + "x" * 100001 + "'")
        # Rejected at the schema layer (422) or executor layer (413) — both enforce the cap.
        assert response.status_code in {413, 422}

    def test_excessive_columns(self, client):
        database_id = create_db(client)
        wide = "SELECT " + ",".join(f"{i} AS c{i}" for i in range(2000))
        response = query(client, database_id, wide)
        # Either accepted with caps or rejected — must not crash the worker.
        assert response.status_code in {200, 400, 413}


class TestIsolationAndPaths:
    def test_database_id_path_traversal_rejected(self, client):
        for bad_id in ("../app", "..%2F..%2Fetc", "a/b", "..", ""):
            if not bad_id:
                continue
            response = client.get(f"/api/databases/{bad_id}/schema")
            assert response.status_code in {400, 404, 422}, (bad_id, response.status_code)

    def test_cannot_query_other_users_database(self, client, tmp_path):
        owner_db = create_db(client)
        other = TestClient(client.app)
        other.post("/api/auth/register", json={"username": f"oth-{uuid4().hex[:8]}", "password": "test-password-123"})
        # Other user gets 404 for schema/query on owner's database id.
        assert other.get(f"/api/databases/{owner_db}/schema").status_code == 404
        assert query(other, owner_db, "SELECT 1").status_code == 404

    def test_import_rejects_non_sqlite_and_validates_header(self, client, tmp_path):
        fake = tmp_path / "fake.sqlite3"
        fake.write_bytes(b"not a sqlite database at all" + b"x" * 100)
        response = client.post("/api/databases/import", params={"name": "Fake"}, content=fake.read_bytes())
        assert response.status_code == 400

    def test_import_size_limit_configurable(self, tmp_path):
        settings = Settings(data_directory=tmp_path / "data", query_timeout_seconds=2, max_import_size_bytes=64)
        ratelimit.limiter.reset()
        app = create_app(settings)
        with TestClient(app) as test_client:
            test_client.post("/api/auth/register", json={"username": f"imp-{uuid4().hex[:8]}", "password": "test-password-123"})
            big = sqlite3.connect(":memory:")
            big.execute("CREATE TABLE t (x)")
            blob = tmp_path / "big.sqlite3"
            disk = sqlite3.connect(blob)
            disk.execute("CREATE TABLE t (x)")
            disk.execute("INSERT INTO t VALUES (zeroblob(500))")
            disk.commit()
            disk.close()
            big.close()
            response = test_client.post(
                "/api/databases/import",
                params={"name": "Big"},
                content=blob.read_bytes(),
            )
            assert response.status_code == 413


class TestAuthBoundary:
    def test_unauthenticated_access_denied(self, anonymous_client):
        assert anonymous_client.get("/api/databases").status_code == 401
        assert anonymous_client.post("/api/query", json={"database_id": "x", "sql": "SELECT 1"}).status_code == 401
        assert anonymous_client.get("/api/history").status_code == 401
        assert anonymous_client.get("/api/metrics").status_code == 200  # ops endpoint, no user data

    def test_session_cookie_flags(self, client):
        # Register a fresh user and inspect Set-Cookie attributes.
        fresh = TestClient(client.app)
        response = fresh.post(
            "/api/auth/register",
            json={"username": f"ck-{uuid4().hex[:8]}", "password": "test-password-123"},
        )
        assert response.status_code == 201
        cookie = response.headers.get("set-cookie", "")
        assert "httponly" in cookie.lower()
        assert "samesite=lax" in cookie.lower()
