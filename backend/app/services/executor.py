from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
import time
from pathlib import Path
from typing import Any

from app.core.errors import QueryLabError

SQL_LEADING_COMMENTS = re.compile(r"\A(?:\s|--[^\n]*(?:\n|$)|/\*.*?\*/)*", re.DOTALL)
TRANSACTION_PREFIX = re.compile(r"^(?:BEGIN|COMMIT|END|ROLLBACK|SAVEPOINT|RELEASE)\b", re.IGNORECASE)
# REINDEX is included because a bare `REINDEX` never invokes the SQLite
# authorizer (unlike `REINDEX name`), so it would otherwise execute silently.
BLOCKED_PREFIX = re.compile(r"^(?:ATTACH|DETACH|VACUUM|PRAGMA|LOAD|REINDEX)\b", re.IGNORECASE)
EXPLAIN_PREFIX = re.compile(r"^EXPLAIN\b", re.IGNORECASE)

WRITE_ACTIONS = {
    getattr(sqlite3, name)
    for name in (
        "SQLITE_INSERT",
        "SQLITE_UPDATE",
        "SQLITE_DELETE",
        "SQLITE_CREATE_INDEX",
        "SQLITE_CREATE_TABLE",
        "SQLITE_CREATE_TEMP_INDEX",
        "SQLITE_CREATE_TEMP_TABLE",
        "SQLITE_CREATE_TEMP_TRIGGER",
        "SQLITE_CREATE_TEMP_VIEW",
        "SQLITE_CREATE_TRIGGER",
        "SQLITE_CREATE_VIEW",
        "SQLITE_DROP_INDEX",
        "SQLITE_DROP_TABLE",
        "SQLITE_DROP_TEMP_INDEX",
        "SQLITE_DROP_TEMP_TABLE",
        "SQLITE_DROP_TEMP_TRIGGER",
        "SQLITE_DROP_TEMP_VIEW",
        "SQLITE_DROP_TRIGGER",
        "SQLITE_DROP_VIEW",
        "SQLITE_ALTER_TABLE",
        "SQLITE_REINDEX",
        "SQLITE_ANALYZE",
        "SQLITE_CREATE_VTABLE",
        "SQLITE_DROP_VTABLE",
    )
    if hasattr(sqlite3, name)
}
BLOCKED_ACTIONS = {
    getattr(sqlite3, name)
    for name in ("SQLITE_ATTACH", "SQLITE_DETACH", "SQLITE_PRAGMA", "SQLITE_LOAD_EXTENSION")
    if hasattr(sqlite3, name)
}


def statement_text(sql: str, max_chars: int) -> str:
    if not isinstance(sql, str) or not sql.strip():
        raise QueryLabError(400, "Write a SQL statement to run.")
    if len(sql) > max_chars:
        raise QueryLabError(413, f"SQL is limited to {max_chars:,} characters.")
    statement = SQL_LEADING_COMMENTS.sub("", sql, count=1).strip()
    if not statement:
        raise QueryLabError(400, "Write a SQL statement to run.")
    if ";" in statement.rstrip(";").rstrip():
        raise QueryLabError(400, "Run one SQL statement at a time. Separate statements with semicolons are not supported.")
    if TRANSACTION_PREFIX.match(statement):
        raise QueryLabError(
            400,
            "QueryLab manages transactions for each statement. BEGIN, COMMIT, ROLLBACK, and SAVEPOINT commands are disabled.",
        )
    if BLOCKED_PREFIX.match(statement):
        raise QueryLabError(400, "ATTACH, DETACH, VACUUM, PRAGMA, LOAD, and REINDEX statements are disabled in QueryLab.")
    return statement.rstrip(";").strip()


def safe_json_value(value: Any) -> Any:
    if isinstance(value, bytes):
        return {"type": "blob", "bytes": len(value), "preview": value[:32].hex()}
    if isinstance(value, float) and value != value:
        return None
    return value


def quote_identifier(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


class SqliteExecutor:
    def __init__(self, *, max_result_rows: int = 5_000, max_result_bytes: int = 4_000_000, timeout_seconds: float = 5.0):
        self.max_result_rows = max_result_rows
        self.max_result_bytes = max_result_bytes
        self.timeout_seconds = timeout_seconds

    def connect(self, path: Path, *, read_only: bool = False) -> sqlite3.Connection:
        uri = path.resolve().as_uri() + ("?mode=ro" if read_only else "")
        connection = sqlite3.connect(uri, uri=True, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=10000")
        connection.execute("PRAGMA trusted_schema=OFF")
        return connection

    @staticmethod
    def _columns(cursor: sqlite3.Cursor) -> list[str]:
        raw = [item[0] for item in (cursor.description or [])]
        columns: list[str] = []
        used: set[str] = set()
        for index, name in enumerate(raw):
            base = name or f"column_{index + 1}"
            candidate = base
            suffix = 2
            while candidate in used:
                candidate = f"{base} ({suffix})"
                suffix += 1
            columns.append(candidate)
            used.add(candidate)
        return columns

    @staticmethod
    def _column_type(value: Any) -> str:
        if isinstance(value, dict) and value.get("type") == "blob":
            return "blob"
        if isinstance(value, bool):
            return "boolean"
        if isinstance(value, int):
            return "integer"
        if isinstance(value, float):
            return "real"
        if isinstance(value, str):
            return "text"
        if value is None:
            return "null"
        return "unknown"

    @classmethod
    def _column_types(cls, columns: list[str], rows: list[dict[str, Any]]) -> list[str]:
        types: list[str] = []
        for column in columns:
            inferred = "unknown"
            for row in rows:
                value = row.get(column)
                if value is not None:
                    inferred = cls._column_type(value)
                    break
            types.append(inferred)
        return types

    @staticmethod
    def _rows(cursor: sqlite3.Cursor, columns: list[str], limit: int, max_bytes: int) -> tuple[list[dict[str, Any]], bool]:
        if not columns:
            return [], False
        rows: list[dict[str, Any]] = []
        total_bytes = 2
        fetched = 0
        truncated = False
        stop = False
        while fetched <= limit and not stop:
            wanted = min(200, limit + 1 - fetched)
            if wanted <= 0:
                break
            chunk = cursor.fetchmany(wanted)
            if not chunk:
                break
            for row in chunk:
                fetched += 1
                if fetched > limit:
                    truncated = True
                    stop = True
                    break
                record = {column: safe_json_value(value) for column, value in zip(columns, row)}
                row_bytes = len(json.dumps(record, separators=(",", ":"), default=str))
                if total_bytes + row_bytes > max_bytes:
                    truncated = True
                    stop = True
                    break
                rows.append(record)
                total_bytes += row_bytes
        if not truncated and len(rows) == limit:
            truncated = bool(cursor.fetchmany(1))
        return rows, truncated

    def execute(
        self,
        path: Path,
        sql: str,
        *,
        confirmed: bool = False,
        explain: bool = False,
        read_only: bool = False,
        max_sql_chars: int = 100_000,
    ) -> dict[str, Any]:
        statement = statement_text(sql, max_sql_chars)
        if explain and EXPLAIN_PREFIX.match(statement):
            raise QueryLabError(400, "Enter a query or data statement; QueryLab adds EXPLAIN QUERY PLAN for you.")
        query = f"EXPLAIN QUERY PLAN {statement}" if explain else statement
        connection = self.connect(path, read_only=read_only)
        started = time.perf_counter()
        deadline = started + self.timeout_seconds
        requires_confirmation = False
        readonly_denied = False
        write_seen = False

        def progress() -> int:
            return 1 if time.perf_counter() > deadline else 0

        def authorize(action: int, arg1: str | None, arg2: str | None, database: str | None, trigger: str | None) -> int:
            nonlocal requires_confirmation, readonly_denied, write_seen
            if action in BLOCKED_ACTIONS:
                return sqlite3.SQLITE_DENY
            if action in WRITE_ACTIONS:
                write_seen = True
                if read_only:
                    readonly_denied = True
                    return sqlite3.SQLITE_DENY
                if confirmed:
                    return sqlite3.SQLITE_OK
                requires_confirmation = True
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        try:
            connection.set_progress_handler(progress, 1000)
            connection.set_authorizer(authorize)
            changes_before = connection.total_changes
            if confirmed:
                connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(query)
            columns = self._columns(cursor)
            rows, truncated = self._rows(cursor, columns, self.max_result_rows, self.max_result_bytes)
            changes = connection.total_changes - changes_before
            if confirmed and connection.in_transaction:
                connection.commit()
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            if explain:
                statement_type = "explain"
            elif columns:
                statement_type = "query"
            else:
                statement_type = "change"
            return {
                "columns": columns,
                "column_types": self._column_types(columns, rows),
                "rows": rows,
                "row_count": len(rows),
                "truncated": truncated,
                "changes": changes,
                "duration_ms": duration_ms,
                "statement_type": statement_type,
                "sql": statement,
            }
        except sqlite3.DatabaseError as error:
            if connection.in_transaction:
                connection.rollback()
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            if readonly_denied:
                raise QueryLabError(403, "This database is read-only. Install or create a writable user database to run changes.") from error
            if requires_confirmation:
                raise QueryLabError(
                    409,
                    {
                        "message": "This statement changes database content or schema.",
                        "confirmation_required": True,
                        "duration_ms": duration_ms,
                    },
                ) from error
            message = str(error)
            if "interrupted" in message.lower():
                raise QueryLabError(408, f"Query exceeded the {self.timeout_seconds:g}-second execution limit and was interrupted.") from error
            raise QueryLabError(400, f"SQLite error: {message}") from error
        finally:
            connection.close()

    def preview(self, path: Path, table: str, limit: int) -> dict[str, Any]:
        safe_limit = max(1, min(limit, 500))
        connection = self.connect(path, read_only=True)
        try:
            cursor = connection.execute(f"SELECT * FROM {quote_identifier(table)} LIMIT ?", (safe_limit,))
            columns = self._columns(cursor)
            rows, truncated = self._rows(cursor, columns, safe_limit, self.max_result_bytes)
            return {"columns": columns, "column_types": self._column_types(columns, rows), "rows": rows, "row_count": len(rows), "truncated": truncated}
        except sqlite3.DatabaseError as error:
            raise QueryLabError(400, f"SQLite error: {error}") from error
        finally:
            connection.close()

    def export_csv(self, path: Path, sql: str, *, max_sql_chars: int, read_only: bool = False) -> tuple[str, dict[str, Any], bool]:
        result = self.execute(path, sql, confirmed=False, read_only=read_only, max_sql_chars=max_sql_chars)
        if result["statement_type"] != "query":
            raise QueryLabError(400, "Only read-query results can be exported.")
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=result["columns"], extrasaction="ignore", lineterminator="\r\n")
        writer.writeheader()
        for row in result["rows"]:
            safe_row = {}
            for key, value in row.items():
                if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
                    value = "'" + value
                elif isinstance(value, dict) and value.get("type") == "blob":
                    value = f"<blob {value.get('bytes', 0)} bytes>"
                safe_row[key] = value
            writer.writerow(safe_row)
        return "\ufeff" + output.getvalue(), result, result["truncated"]

    def plan_summary(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        details = [str(row.get("detail", "")) for row in rows]
        text = " ".join(details).upper()
        scans = sum(1 for detail in details if "SCAN" in detail.upper())
        searches = sum(1 for detail in details if "SEARCH" in detail.upper())
        sorts = sum(1 for detail in details if "USE TEMP B-TREE" in detail.upper() or "SORT" in detail.upper())
        return {
            "scan_count": scans,
            "search_count": searches,
            "sort_or_temp_btree_count": sorts,
            "uses_index": searches > 0,
            "summary": (
                "SQLite reports at least one index search."
                if searches
                else "SQLite reports table scans; inspect whether filters or joins can use indexes."
            ),
            "notes": [
                "EXPLAIN QUERY PLAN shows SQLite's chosen plan, not a guaranteed optimal plan.",
                "SCAN means SQLite reads rows sequentially; SEARCH means it can seek through an index where available.",
                "QueryLab reports plan evidence only and does not invent optimization recommendations.",
            ],
            "keyword_flags": {"scan": "SCAN" in text, "search": "SEARCH" in text, "sort": "SORT" in text or "TEMP B-TREE" in text},
        }


def json_ready(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))
