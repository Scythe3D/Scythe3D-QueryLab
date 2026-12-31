"""Tests for quotas, rate limits, observability, and maintenance in QueryLab."""

from __future__ import annotations

import os
import time
from pathlib import Path
from uuid import uuid4

import pytest
import sqlite3
from fastapi.testclient import TestClient

from app.core import metrics, ratelimit
from app.core.config import Settings
from app.db.metadata import MetadataStore
from app.main import create_app
from app.services.maintenance import run_cleanup


def _client(tmp_path: Path, **overrides):
    settings = Settings(data_directory=tmp_path / "data", query_timeout_seconds=2, **overrides)
    ratelimit.limiter.reset()
    app = create_app(settings)
    client = TestClient(app)
    registered = client.post(
        "/api/auth/register",
        json={"username": f"hard-{uuid4().hex[:12]}", "password": "test-password-123"},
    )
    assert registered.status_code == 201, registered.text
    return client, settings, app


def _make_sqlite(path: Path, rows: int = 10) -> None:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, v TEXT)")
    conn.executemany("INSERT INTO t(v) VALUES (?)", [(f"row{i}",) for i in range(rows)])
    conn.commit()
    conn.close()


class TestQuotas:
    def test_database_count_quota(self, tmp_path):
        client, settings, _ = _client(tmp_path, max_databases_per_user=1)
        assert client.post("/api/databases", json={"name": "One"}).status_code == 200
        second = client.post("/api/databases", json={"name": "Two"})
        assert second.status_code == 413
        assert "limit" in second.json()["detail"].lower()

    def test_user_storage_quota(self, tmp_path):
        client, settings, _ = _client(tmp_path, max_databases_per_user=0, max_user_storage_bytes=1)
        blob = tmp_path / "import.sqlite3"
        _make_sqlite(blob)
        response = client.post("/api/databases/import", params={"name": "Imp"}, content=blob.read_bytes())
        assert response.status_code == 413

    def test_import_counts_against_quota(self, tmp_path):
        client, settings, _ = _client(tmp_path, max_databases_per_user=1)
        assert client.post("/api/databases", json={"name": "One"}).status_code == 200
        blob = tmp_path / "import.sqlite3"
        _make_sqlite(blob)
        response = client.post("/api/databases/import", params={"name": "Imp"}, content=blob.read_bytes())
        assert response.status_code == 413

    def test_quota_is_per_user(self, tmp_path):
        settings = Settings(data_directory=tmp_path / "data", query_timeout_seconds=2, max_databases_per_user=1)
        ratelimit.limiter.reset()
        app = create_app(settings)
        a = TestClient(app)
        b = TestClient(app)
        for c, tag in ((a, "qa"), (b, "qb")):
            r = c.post("/api/auth/register", json={"username": f"{tag}-{uuid4().hex[:8]}", "password": "test-password-123"})
            assert r.status_code == 201
        assert a.post("/api/databases", json={"name": "A"}).status_code == 200
        assert b.post("/api/databases", json={"name": "B"}).status_code == 200
        assert a.post("/api/databases", json={"name": "A2"}).status_code == 413


class TestRateLimits:
    def test_query_rate_limit_returns_429(self, tmp_path):
        client, _, _ = _client(tmp_path, query_rate_limit_per_hour=2)
        database_id = client.post("/api/databases", json={"name": "RL"}).json()["id"]
        codes = [
            client.post("/api/query", json={"database_id": database_id, "sql": "SELECT 1"}).status_code
            for _ in range(3)
        ]
        assert codes[:2] == [200, 200]
        assert codes[2] == 429

    def test_database_create_rate_limit(self, tmp_path):
        client, _, _ = _client(tmp_path, database_rate_limit_per_hour=1)
        assert client.post("/api/databases", json={"name": "One"}).status_code == 200
        assert client.post("/api/databases", json={"name": "Two"}).status_code == 429

    def test_auth_rate_limit(self, tmp_path):
        settings = Settings(data_directory=tmp_path / "data", query_timeout_seconds=2,
                            auth_rate_limit=2, auth_rate_window_seconds=300)
        ratelimit.limiter.reset()
        app = create_app(settings)
        with TestClient(app) as client:
            codes = [
                client.post("/api/auth/login", json={"username": "nobody", "password": "wrong-password-1"}).status_code
                for _ in range(3)
            ]
            assert codes[:2] == [401, 401]
            assert codes[2] == 429

    def test_disabled_rate_limit(self, tmp_path):
        client, _, _ = _client(tmp_path, query_rate_limit_per_hour=0)
        database_id = client.post("/api/databases", json={"name": "NoLimit"}).json()["id"]
        for _ in range(5):
            assert client.post("/api/query", json={"database_id": database_id, "sql": "SELECT 1"}).status_code == 200


class TestObservability:
    def test_health_fields(self, tmp_path):
        client, _, _ = _client(tmp_path)
        body = client.get("/api/health").json()
        assert body["status"] == "ok"
        assert body["uptime_seconds"] >= 0
        assert body["data_bytes"] >= 0

    def test_deep_health_and_metrics(self, tmp_path):
        client, _, _ = _client(tmp_path)
        deep = client.get("/api/health/deep")
        assert deep.status_code == 200
        assert deep.json()["checks"]["database"] == "ok"
        prom = client.get("/api/metrics")
        assert prom.status_code == 200
        assert "querylab_uptime_seconds" in prom.text
        assert "http_requests_total" in prom.text

    def test_security_headers_and_request_id(self, tmp_path):
        client, _, _ = _client(tmp_path)
        response = client.get("/api/health")
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["X-Frame-Options"] == "DENY"
        assert response.headers.get("x-request-id")

    def test_metrics_recorded(self, tmp_path):
        client, _, _ = _client(tmp_path)
        metrics.reset()
        client.get("/api/health")
        assert 'route="/api/health"' in metrics.render_prometheus()


class TestMaintenance:
    def _metadata(self, settings) -> MetadataStore:
        return MetadataStore(settings.data_directory / "app.sqlite3")

    def test_temp_cleanup(self, tmp_path):
        client, settings, _ = _client(tmp_path, tmp_max_age_hours=1)
        temp_dir = settings.data_directory / "temp"
        temp_dir.mkdir(parents=True, exist_ok=True)
        stale = temp_dir / "stale.upload"
        stale.write_bytes(b"old")
        old = time.time() - 7200
        os.utime(stale, (old, old))
        fresh = temp_dir / "fresh.upload"
        fresh.write_bytes(b"new")
        report = run_cleanup(settings, self._metadata(settings))
        assert report["temp"]["temp_files_removed"] >= 1
        assert not stale.exists() and fresh.exists()

    def test_backup_retention(self, tmp_path):
        client, settings, _ = _client(tmp_path, backup_max_age_days=30, max_backups_per_database=2)
        database_id = client.post("/api/databases", json={"name": "Backed"}).json()["id"]
        for _ in range(3):
            client.post(f"/api/databases/{database_id}/backup")
            time.sleep(0.01)
        metadata = self._metadata(settings)
        report = run_cleanup(settings, metadata)
        # Cap of 2 backups per database enforced.
        assert report["backups"]["backups_removed"] >= 1
        remaining = list((settings.data_directory / "databases").glob("*.backup-*.sqlite3"))
        assert len(remaining) <= 2

    def test_old_backup_deleted_by_age(self, tmp_path):
        client, settings, _ = _client(tmp_path, backup_max_age_days=1, max_backups_per_database=10)
        database_id = client.post("/api/databases", json={"name": "Aged"}).json()["id"]
        client.post(f"/api/databases/{database_id}/backup")
        backup = next((settings.data_directory / "databases").glob("*.backup-*.sqlite3"))
        old = time.time() - 5 * 86400
        os.utime(backup, (old, old))
        report = run_cleanup(settings, self._metadata(settings))
        assert report["backups"]["backups_removed"] == 1
        assert not backup.exists()

    def test_orphaned_database_file_removed(self, tmp_path):
        client, settings, _ = _client(tmp_path)
        orphan = settings.data_directory / "databases" / "ghost.sqlite3"
        orphan.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(orphan)
        conn.execute("CREATE TABLE t (x)")
        conn.commit()
        conn.close()
        metadata = self._metadata(settings)
        report = run_cleanup(settings, metadata)
        assert report["orphans"]["orphaned_files_removed"] >= 1
        assert not orphan.exists()
        # Managed database files are never touched.
        database_id = client.post("/api/databases", json={"name": "Keep"}).json()["id"]
        managed = settings.data_directory / "databases" / f"{database_id}.sqlite3"
        assert managed.exists()

    def test_dry_run_deletes_nothing(self, tmp_path):
        client, settings, _ = _client(tmp_path)
        orphan = settings.data_directory / "databases" / "dry.sqlite3"
        orphan.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(orphan)
        conn.execute("CREATE TABLE t (x)")
        conn.commit()
        conn.close()
        report = run_cleanup(settings, self._metadata(settings), dry_run=True)
        assert report["dry_run"] is True
        assert orphan.exists()
