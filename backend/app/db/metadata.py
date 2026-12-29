from __future__ import annotations

import re
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.errors import QueryLabError


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id() -> str:
    return str(uuid.uuid4())


class MetadataStore:
    def __init__(self, path: Path, history_limit: int = 500):
        self.path = path
        self.history_limit = max(50, history_limit)
        self.lock = threading.RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS databases (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    kind TEXT NOT NULL CHECK(kind IN ('user','sample','exercise')),
                    sample_key TEXT,
                    path TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE UNIQUE INDEX IF NOT EXISTS idx_databases_sample_key
                    ON databases(sample_key) WHERE sample_key IS NOT NULL;
                CREATE TABLE IF NOT EXISTS saved_queries (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    sql TEXT NOT NULL,
                    database_id TEXT,
                    folder TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_saved_queries_updated
                    ON saved_queries(updated_at DESC);
                CREATE TABLE IF NOT EXISTS query_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    database_id TEXT,
                    database_name TEXT NOT NULL DEFAULT '',
                    sql TEXT NOT NULL,
                    status TEXT NOT NULL,
                    duration_ms REAL NOT NULL DEFAULT 0,
                    row_count INTEGER NOT NULL DEFAULT 0,
                    message TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_query_history_created
                    ON query_history(created_at DESC, id DESC);
                CREATE TABLE IF NOT EXISTS exercise_progress (
                    owner_id TEXT NOT NULL,
                    exercise_id TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'not_started',
                    attempts INTEGER NOT NULL DEFAULT 0,
                    completed_at TEXT,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (owner_id, exercise_id)
                );
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    username TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    is_guest INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS auth_sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_auth_sessions_user ON auth_sessions(user_id);
                """
            )
            self._migrate()

    def _migrate(self) -> None:
        with self.lock, self.connect() as connection:
            for table in ("databases", "saved_queries", "query_history"):
                columns = {row[1] for row in connection.execute(f"PRAGMA table_info({table})").fetchall()}
                if "owner_id" not in columns:
                    connection.execute(f"ALTER TABLE {table} ADD COLUMN owner_id TEXT")
            progress_columns = {row[1] for row in connection.execute("PRAGMA table_info(exercise_progress)")}
            if "owner_id" not in progress_columns:
                connection.executescript(
                    """
                    CREATE TABLE exercise_progress_new (
                        owner_id TEXT NOT NULL,
                        exercise_id TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'not_started',
                        attempts INTEGER NOT NULL DEFAULT 0,
                        completed_at TEXT,
                        updated_at TEXT NOT NULL,
                        PRIMARY KEY (owner_id, exercise_id)
                    );
                    INSERT INTO exercise_progress_new(owner_id, exercise_id, status, attempts, completed_at, updated_at)
                        SELECT 'legacy', exercise_id, status, attempts, completed_at, updated_at FROM exercise_progress;
                    DROP TABLE exercise_progress;
                    ALTER TABLE exercise_progress_new RENAME TO exercise_progress;
                    """
                )
            indexes = {row[1] for row in connection.execute("PRAGMA index_list(databases)").fetchall()}
            if "idx_databases_sample_key" in indexes:
                connection.execute("DROP INDEX idx_databases_sample_key")
            connection.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_databases_sample_owner ON databases(sample_key, owner_id) WHERE sample_key IS NOT NULL"
            )

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=10000")
        return connection

    @staticmethod
    def _database(row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        return {
            "id": row["id"],
            "name": row["name"],
            "kind": row["kind"],
            "sample_key": row["sample_key"],
            "path": row["path"],
            "owner_id": row["owner_id"] if "owner_id" in row.keys() else None,
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def list_databases(self, kinds: tuple[str, ...] = ("user", "sample"), owner_id: str | None = None) -> list[dict[str, Any]]:
        marks = ",".join("?" for _ in kinds)
        clauses = [f"kind IN ({marks})"]
        params: list[Any] = list(kinds)
        if owner_id is not None:
            clauses.append("(kind = 'sample' OR owner_id = ?)")
            params.append(owner_id)
        with self.lock, self.connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM databases WHERE {' AND '.join(clauses)} ORDER BY kind, name COLLATE NOCASE",
                params,
            ).fetchall()
        return [self._database(row) for row in rows if self._database(row)]

    def get_database(self, database_id: str, owner_id: str | None = None) -> dict[str, Any]:
        with self.lock, self.connect() as connection:
            row = connection.execute("SELECT * FROM databases WHERE id=?", (database_id,)).fetchone()
        database = self._database(row)
        if database is None or (owner_id is not None and database["kind"] != "sample" and database.get("owner_id") != owner_id):
            raise QueryLabError(404, "Database not found.")
        return database

    def get_database_by_sample(self, sample_key: str) -> dict[str, Any] | None:
        with self.lock, self.connect() as connection:
            row = connection.execute("SELECT * FROM databases WHERE sample_key=?", (sample_key,)).fetchone()
        return self._database(row)

    def upsert_database(
        self,
        *,
        database_id: str,
        name: str,
        kind: str,
        path: Path,
        sample_key: str | None = None,
        owner_id: str | None = None,
    ) -> dict[str, Any]:
        timestamp = utc_now()
        with self.lock, self.connect() as connection:
            connection.execute(
                """
                INSERT INTO databases(id,name,kind,sample_key,path,owner_id,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    kind=excluded.kind,
                    sample_key=excluded.sample_key,
                    path=excluded.path,
                    owner_id=excluded.owner_id,
                    updated_at=excluded.updated_at
                """,
                (database_id, name, kind, sample_key, str(path), owner_id, timestamp, timestamp),
            )
            row = connection.execute("SELECT * FROM databases WHERE id=?", (database_id,)).fetchone()
        return self._database(row)  # type: ignore[return-value]

    def rename_database(self, database_id: str, name: str) -> dict[str, Any]:
        timestamp = utc_now()
        with self.lock, self.connect() as connection:
            cursor = connection.execute(
                "UPDATE databases SET name=?, updated_at=? WHERE id=?",
                (name, timestamp, database_id),
            )
            if cursor.rowcount == 0:
                raise QueryLabError(404, "Database not found.")
            row = connection.execute("SELECT * FROM databases WHERE id=?", (database_id,)).fetchone()
        return self._database(row)  # type: ignore[return-value]

    def delete_database(self, database_id: str, owner_id: str | None = None) -> None:
        with self.lock, self.connect() as connection:
            cursor = connection.execute("DELETE FROM databases WHERE id=?", (database_id,))
            if cursor.rowcount == 0:
                raise QueryLabError(404, "Database not found.")
            connection.execute(
                "UPDATE saved_queries SET database_id=NULL WHERE database_id=? AND owner_id IS ?",
                (database_id, owner_id),
            )

    def list_saved_queries(self, search: str = "", database_id: str | None = None, owner_id: str | None = None) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if owner_id is not None:
            clauses.append("owner_id IS ?")
            params.append(owner_id)
        if database_id:
            clauses.append("database_id=?")
            params.append(database_id)
        if search:
            clauses.append("(name LIKE ? OR sql LIKE ? OR folder LIKE ?)")
            params.extend([f"%{search}%"] * 3)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.lock, self.connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM saved_queries {where} ORDER BY updated_at DESC LIMIT 500",
                params,
            ).fetchall()
        return [dict(row) for row in rows]

    def get_saved_query(self, query_id: str, owner_id: str | None = None) -> dict[str, Any]:
        with self.lock, self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM saved_queries WHERE id=? AND owner_id IS ?",
                (query_id, owner_id),
            ).fetchone()
        if row is None:
            raise QueryLabError(404, "Saved query not found.")
        return dict(row)

    def save_query(self, payload: dict[str, Any], owner_id: str | None = None) -> dict[str, Any]:
        query_id = str(payload.get("id") or new_id())
        name = str(payload.get("name", "")).strip()
        sql = str(payload.get("sql", ""))
        database_id = payload.get("database_id") or None
        folder = str(payload.get("folder", "")).strip()[:80]
        if not name or len(name) > 120:
            raise QueryLabError(400, "Give this query a name of 1 to 120 characters.")
        if not sql.strip() or len(sql) > 100_000:
            raise QueryLabError(400, "Saved SQL must contain 1 to 100,000 characters.")
        timestamp = utc_now()
        with self.lock, self.connect() as connection:
            existing = connection.execute(
                "SELECT created_at FROM saved_queries WHERE id=? AND owner_id IS ?",
                (query_id, owner_id),
            ).fetchone()
            if payload.get("id") and existing is None:
                raise QueryLabError(404, "Saved query not found.")
            created_at = existing["created_at"] if existing else timestamp
            connection.execute(
                """
                INSERT INTO saved_queries(id,name,sql,database_id,folder,owner_id,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    sql=excluded.sql,
                    database_id=excluded.database_id,
                    folder=excluded.folder,
                    updated_at=excluded.updated_at
                """,
                (query_id, name, sql, database_id, folder, owner_id, created_at, timestamp),
            )
            row = connection.execute(
                "SELECT * FROM saved_queries WHERE id=? AND owner_id IS ?",
                (query_id, owner_id),
            ).fetchone()
        return dict(row)

    def delete_saved_query(self, query_id: str, owner_id: str | None = None) -> None:
        with self.lock, self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM saved_queries WHERE id=? AND owner_id IS ?",
                (query_id, owner_id),
            )
            if cursor.rowcount == 0:
                raise QueryLabError(404, "Saved query not found.")

    def record_history(
        self,
        *,
        database_id: str | None,
        database_name: str,
        sql: str,
        status: str,
        duration_ms: float,
        row_count: int,
        message: str = "",
        owner_id: str | None = None,
    ) -> None:
        with self.lock, self.connect() as connection:
            connection.execute(
                """
                INSERT INTO query_history(database_id,database_name,sql,status,duration_ms,row_count,message,owner_id,created_at)
                VALUES(?,?,?,?,?,?,?,?,?)
                """,
                (database_id, database_name, sql, status, duration_ms, row_count, message[:2000], owner_id, utc_now()),
            )
            connection.execute(
                """
                DELETE FROM query_history
                WHERE owner_id IS ? AND id NOT IN (
                    SELECT id FROM query_history WHERE owner_id IS ? ORDER BY id DESC LIMIT ?
                )
                """,
                (owner_id, owner_id, self.history_limit),
            )

    def list_history(self, limit: int = 100, database_id: str | None = None, owner_id: str | None = None) -> list[dict[str, Any]]:
        limit = max(1, min(limit, 500))
        clauses: list[str] = []
        params: list[Any] = []
        if owner_id is not None:
            clauses.append("owner_id IS ?")
            params.append(owner_id)
        if database_id:
            clauses.append("database_id=?")
            params.append(database_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self.lock, self.connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM query_history {where} ORDER BY id DESC LIMIT ?",
                params,
            ).fetchall()
        return [dict(row) for row in rows]

    def clear_history(self, database_id: str | None = None, owner_id: str | None = None) -> int:
        with self.lock, self.connect() as connection:
            clauses = []
            params: list[Any] = []
            if owner_id is not None:
                clauses.append("owner_id IS ?")
                params.append(owner_id)
            if database_id:
                clauses.append("database_id=?")
                params.append(database_id)
            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            cursor = connection.execute(f"DELETE FROM query_history {where}", params)
            return cursor.rowcount

    def progress(self, owner_id: str | None = None) -> dict[str, dict[str, Any]]:
        with self.lock, self.connect() as connection:
            if owner_id is None:
                rows = connection.execute("SELECT * FROM exercise_progress").fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM exercise_progress WHERE owner_id IS ?",
                    (owner_id,),
                ).fetchall()
        return {row["exercise_id"]: dict(row) for row in rows}

    def record_exercise_attempt(self, exercise_id: str, passed: bool, owner_id: str | None = None) -> dict[str, Any]:
        timestamp = utc_now()
        with self.lock, self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM exercise_progress WHERE owner_id IS ? AND exercise_id=?",
                (owner_id, exercise_id),
            ).fetchone()
            attempts = (row["attempts"] if row else 0) + 1
            status = "completed" if passed else "in_progress"
            completed_at = timestamp if passed else (row["completed_at"] if row else None)
            connection.execute(
                """
                INSERT INTO exercise_progress(owner_id,exercise_id,status,attempts,completed_at,updated_at)
                VALUES(?,?,?,?,?,?)
                ON CONFLICT(owner_id, exercise_id) DO UPDATE SET
                    status=excluded.status,
                    attempts=excluded.attempts,
                    completed_at=excluded.completed_at,
                    updated_at=excluded.updated_at
                """,
                (owner_id, exercise_id, status, attempts, completed_at, timestamp),
            )
            updated = connection.execute(
                "SELECT * FROM exercise_progress WHERE owner_id IS ? AND exercise_id=?",
                (owner_id, exercise_id),
            ).fetchone()
        return dict(updated)

    def reset_exercise_progress(self, exercise_id: str | None = None, owner_id: str | None = None) -> None:
        with self.lock, self.connect() as connection:
            clauses: list[str] = []
            params: list[Any] = []
            if owner_id is not None:
                clauses.append("owner_id IS ?")
                params.append(owner_id)
            if exercise_id:
                clauses.append("exercise_id=?")
                params.append(exercise_id)
            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            connection.execute(f"DELETE FROM exercise_progress {where}", params)

    # --- Auth ---

    def create_user(self, *, user_id: str, username: str, password_hash: str, is_guest: bool = False) -> dict[str, Any]:
        timestamp = utc_now()
        with self.lock, self.connect() as connection:
            connection.execute(
                "INSERT INTO users(id,username,password_hash,is_guest,created_at) VALUES(?,?,?,?,?)",
                (user_id, username, password_hash, 1 if is_guest else 0, timestamp),
            )
            row = connection.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        return dict(row)

    def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        with self.lock, self.connect() as connection:
            row = connection.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        return dict(row) if row else None

    def get_user(self, user_id: str) -> dict[str, Any] | None:
        with self.lock, self.connect() as connection:
            row = connection.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        return dict(row) if row else None

    def first_user_id(self) -> str | None:
        with self.lock, self.connect() as connection:
            row = connection.execute("SELECT id FROM users ORDER BY created_at ASC, id ASC LIMIT 1").fetchone()
        return row["id"] if row else None

    def claim_unowned_databases(self, owner_id: str) -> None:
        with self.lock, self.connect() as connection:
            connection.execute(
                "UPDATE databases SET owner_id=? WHERE owner_id IS NULL AND kind != 'sample'",
                (owner_id,),
            )
            connection.execute(
                "UPDATE saved_queries SET owner_id=? WHERE owner_id IS NULL",
                (owner_id,),
            )
            connection.execute(
                "UPDATE query_history SET owner_id=? WHERE owner_id IS NULL",
                (owner_id,),
            )

    def create_session(self, *, token_hash: str, user_id: str, expires_at: str) -> None:
        timestamp = utc_now()
        with self.lock, self.connect() as connection:
            connection.execute(
                "INSERT INTO auth_sessions(token_hash,user_id,created_at,expires_at) VALUES(?,?,?,?)",
                (token_hash, user_id, timestamp, expires_at),
            )

    def get_session_user(self, token_hash: str, now_iso: str) -> dict[str, Any] | None:
        with self.lock, self.connect() as connection:
            row = connection.execute(
                "SELECT user_id, expires_at FROM auth_sessions WHERE token_hash=?",
                (token_hash,),
            ).fetchone()
            if row is None:
                return None
            if row["expires_at"] <= now_iso:
                connection.execute("DELETE FROM auth_sessions WHERE token_hash=?", (token_hash,))
                return None
            user = connection.execute("SELECT * FROM users WHERE id=?", (row["user_id"],)).fetchone()
        return dict(user) if user else None

    def delete_session(self, token_hash: str) -> None:
        with self.lock, self.connect() as connection:
            connection.execute("DELETE FROM auth_sessions WHERE token_hash=?", (token_hash,))


def safe_name(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9 _().-]+", "-", value.strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return (cleaned or "QueryLab Database")[:80]
