from __future__ import annotations

import shutil
import sqlite3
import threading
from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.core.errors import QueryLabError
from app.db.metadata import MetadataStore, new_id, safe_name, utc_now
from app.services.executor import SqliteExecutor, quote_identifier
from app.services.samples import SAMPLE_BUILDERS, build_sample, sample_catalog


class DatabaseService:
    def __init__(self, settings: Settings, metadata: MetadataStore, executor: SqliteExecutor):
        self.settings = settings
        self.metadata = metadata
        self.executor = executor
        self.lock = threading.RLock()
        self.user_dir = settings.data_directory / "databases"
        self.sample_dir = settings.data_directory / "samples"
        self.exercise_dir = settings.data_directory / "exercises"
        self.temp_dir = settings.data_directory / "temp"
        self.user_dir.mkdir(parents=True, exist_ok=True)
        self.sample_dir.mkdir(parents=True, exist_ok=True)
        self.exercise_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def _path_for_id(self, database_id: str, *, exercise: bool = False, sample: bool = False) -> Path:
        if exercise:
            root = self.exercise_dir
        elif sample:
            root = self.sample_dir
        else:
            root = self.user_dir
        path = (root / f"{database_id}.sqlite3").resolve()
        if path.parent != root.resolve() or not path.name.endswith(".sqlite3"):
            raise QueryLabError(400, "Invalid database identifier.")
        return path

    def _public_database(self, record: dict[str, Any]) -> dict[str, Any]:
        path = Path(record["path"])
        info = {
            "id": record["id"],
            "name": record["name"],
            "kind": record["kind"],
            "sample_key": record["sample_key"],
            "created_at": record["created_at"],
            "updated_at": record["updated_at"],
            "bytes": path.stat().st_size if path.exists() else 0,
        }
        if record["kind"] == "sample" and record.get("sample_key"):
            catalog = {item["id"]: item for item in sample_catalog()}
            info["sample"] = catalog.get(record["sample_key"])
        return info

    def list_databases(self, owner_id: str | None = None) -> list[dict[str, Any]]:
        return [
            self._public_database(record)
            for record in self.metadata.list_databases(("user", "sample"), owner_id=owner_id)
        ]

    def sample_catalog(self) -> list[dict[str, Any]]:
        records = {record.get("sample_key"): record for record in self.metadata.list_databases(("sample",))}
        result = []
        for item in sample_catalog():
            record = records.get(item["id"])
            result.append({**item, "installed": record is not None, "database_id": record["id"] if record else None})
        return result

    def _validate_sqlite_file(self, path: Path) -> None:
        try:
            with path.open("rb") as source:
                header = source.read(16)
        except OSError as error:
            raise QueryLabError(400, f"Could not read that file: {error}") from error
        if header != b"SQLite format 3\x00":
            raise QueryLabError(400, "That file does not have a valid SQLite database header.")
        try:
            connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
            connection.execute("PRAGMA quick_check").fetchone()
            connection.close()
        except sqlite3.DatabaseError as error:
            raise QueryLabError(400, f"Could not open this SQLite database: {error}") from error

    def create_database(self, name: str, source_path: str | None = None, owner_id: str | None = None) -> dict[str, Any]:
        from app.services.quotas import check_database_quota

        clean_name = safe_name(name)
        database_id = new_id()
        target = self._path_for_id(database_id)
        with self.lock:
            if source_path:
                source = Path(source_path).expanduser().resolve(strict=False)
                if not source.is_file():
                    raise QueryLabError(404, "Source database file not found.")
                source_size = source.stat().st_size
                if source_size > self.settings.max_import_size_bytes:
                    raise QueryLabError(
                        413,
                        f"Imported SQLite files are limited to {self.settings.max_import_size_bytes:,} bytes.",
                    )
                check_database_quota(self.metadata, self.settings, owner_id, source_size)
                self._validate_sqlite_file(source)
                shutil.copy2(source, target)
            else:
                check_database_quota(self.metadata, self.settings, owner_id)
                connection = sqlite3.connect(target)
                connection.execute("PRAGMA user_version=1")
                connection.close()
            record = self.metadata.upsert_database(
                database_id=database_id,
                name=clean_name,
                kind="user",
                path=target,
                owner_id=owner_id,
            )
        return self._public_database(record)

    def install_sample(self, sample_key: str) -> dict[str, Any]:
        if sample_key not in SAMPLE_BUILDERS:
            raise QueryLabError(404, "Unknown sample database.")
        existing = self.metadata.get_database_by_sample(sample_key)
        if existing:
            return self._public_database(existing)
        database_id = new_id()
        target = self._path_for_id(database_id, sample=True)
        with self.lock:
            if target.exists():
                target.unlink()
            build_sample(sample_key, target)
            record = self.metadata.upsert_database(
                database_id=database_id,
                name=SAMPLE_BUILDERS[sample_key][0],
                kind="sample",
                path=target,
                sample_key=sample_key,
            )
        return self._public_database(record)

    def get_record(self, database_id: str, owner_id: str | None = None) -> dict[str, Any]:
        return self.metadata.get_database(database_id, owner_id=owner_id)

    def get_path(self, database_id: str, owner_id: str | None = None) -> Path:
        record = self.get_record(database_id, owner_id=owner_id)
        path = Path(record["path"]).resolve()
        allowed_roots = [self.user_dir.resolve(), self.sample_dir.resolve(), self.exercise_dir.resolve()]
        if not any(path == root or root in path.parents for root in allowed_roots):
            raise QueryLabError(400, "Database path is outside QueryLab managed storage.")
        if not path.is_file():
            raise QueryLabError(404, "Database file is missing.")
        return path

    def rename_database(self, database_id: str, name: str, owner_id: str | None = None) -> dict[str, Any]:
        record = self.get_record(database_id, owner_id=owner_id)
        if record["kind"] == "exercise":
            raise QueryLabError(400, "Exercise databases cannot be renamed.")
        renamed = self.metadata.rename_database(database_id, safe_name(name))
        return self._public_database(renamed)

    def delete_database(self, database_id: str, owner_id: str | None = None) -> None:
        record = self.get_record(database_id, owner_id=owner_id)
        if record["kind"] != "user":
            raise QueryLabError(400, "Sample databases are managed by QueryLab and cannot be deleted. Create a user database instead.")
        path = Path(record["path"])
        with self.lock:
            self.metadata.delete_database(database_id, owner_id=owner_id)
            for suffix in ("", "-wal", "-shm", "-journal"):
                Path(str(path) + suffix).unlink(missing_ok=True)

    def exercise_database(self, exercise_id: str, owner_id: str) -> tuple[dict[str, Any], Path]:
        deterministic_id = f"ex-{owner_id}-{exercise_id}"
        record = self.metadata.get_database(deterministic_id, owner_id=owner_id)
        return record, self.get_path(deterministic_id, owner_id=owner_id)

    def ensure_exercise_database(self, exercise_id: str, sample_key: str, owner_id: str) -> tuple[dict[str, Any], Path]:
        deterministic_id = f"ex-{owner_id}-{exercise_id}"
        try:
            record = self.metadata.get_database(deterministic_id, owner_id=owner_id)
            return record, self.get_path(deterministic_id, owner_id=owner_id)
        except QueryLabError:
            pass
        path = self._path_for_id(deterministic_id, exercise=True)
        with self.lock:
            if path.exists():
                path.unlink()
            build_sample(sample_key, path)
            record = self.metadata.upsert_database(
                database_id=deterministic_id,
                name=f"Exercise: {exercise_id}",
                kind="exercise",
                path=path,
                owner_id=owner_id,
            )
            return record, path

    def schema(self, database_id: str, owner_id: str | None = None) -> dict[str, Any]:
        path = self.get_path(database_id, owner_id=owner_id)
        connection = self.executor.connect(path, read_only=True)
        try:
            objects = connection.execute(
                """
                SELECT type,name,tbl_name,sql
                FROM sqlite_master
                WHERE name NOT LIKE 'sqlite_%'
                ORDER BY CASE type WHEN 'table' THEN 0 WHEN 'view' THEN 1 WHEN 'index' THEN 2 WHEN 'trigger' THEN 3 ELSE 4 END,
                         name COLLATE NOCASE
                LIMIT ?
                """,
                (self.settings.max_schema_objects,),
            ).fetchall()
            tables = []
            for item in objects:
                if item["type"] not in {"table", "view"}:
                    continue
                columns = [dict(row) for row in connection.execute(f"PRAGMA table_info({quote_identifier(item['name'])})").fetchall()]
                foreign_keys = [dict(row) for row in connection.execute(f"PRAGMA foreign_key_list({quote_identifier(item['name'])})").fetchall()] if item["type"] == "table" else []
                indexes = [dict(row) for row in connection.execute(f"PRAGMA index_list({quote_identifier(item['name'])})").fetchall()] if item["type"] == "table" else []
                for index in indexes:
                    index_name = index.get("name")
                    if index_name:
                        index["columns"] = [dict(row) for row in connection.execute(f"PRAGMA index_info({quote_identifier(index_name)})").fetchall()]
                row_count = None
                if item["type"] == "table":
                    try:
                        row_count = connection.execute(f"SELECT COUNT(*) FROM {quote_identifier(item['name'])}").fetchone()[0]
                    except sqlite3.DatabaseError:
                        row_count = None
                tables.append(
                    {
                        "type": item["type"],
                        "name": item["name"],
                        "sql": item["sql"] or "",
                        "columns": columns,
                        "foreign_keys": foreign_keys,
                        "indexes": indexes,
                        "row_count": row_count,
                    }
                )
            other_objects = [
                {"type": item["type"], "name": item["name"], "table_name": item["tbl_name"], "sql": item["sql"] or ""}
                for item in objects
                if item["type"] not in {"table", "view"}
            ]
            return {"tables": tables, "objects": other_objects, "truncated": len(objects) >= self.settings.max_schema_objects}
        except sqlite3.DatabaseError as error:
            raise QueryLabError(400, f"SQLite error: {error}") from error
        finally:
            connection.close()

    def preview(self, database_id: str, table: str, limit: int = 100, owner_id: str | None = None) -> dict[str, Any]:
        path = self.get_path(database_id, owner_id=owner_id)
        schema = self.schema(database_id, owner_id=owner_id)
        names = {item["name"] for item in schema["tables"]}
        if table not in names:
            raise QueryLabError(404, "Table or view not found.")
        result = self.executor.preview(path, table, limit)
        result["table"] = table
        return result

    def integrity_check(self, database_id: str, owner_id: str | None = None) -> dict[str, Any]:
        path = self.get_path(database_id, owner_id=owner_id)
        connection = self.executor.connect(path, read_only=True)
        try:
            rows = [row[0] for row in connection.execute("PRAGMA quick_check").fetchall()]
            return {"ok": rows == ["ok"], "messages": rows[:20]}
        finally:
            connection.close()

    def backup(self, database_id: str, owner_id: str | None = None) -> dict[str, Any]:
        path = self.get_path(database_id, owner_id=owner_id)
        stamp = utc_now().replace(":", "-")
        target = path.with_name(f"{path.stem}.backup-{stamp}.sqlite3")
        suffix = 1
        while target.exists():
            target = path.with_name(f"{path.stem}.backup-{stamp}-{suffix}.sqlite3")
            suffix += 1
        source = self.executor.connect(path, read_only=True)
        destination = sqlite3.connect(target)
        try:
            source.backup(destination)
        finally:
            destination.close()
            source.close()
        return {"name": target.name, "bytes": target.stat().st_size}
