"""Per-user and global storage quotas for QueryLab."""

from __future__ import annotations

import logging
from pathlib import Path

from app.core.config import Settings
from app.core.errors import QueryLabError
from app.db.metadata import MetadataStore

logger = logging.getLogger(__name__)


def directory_size(path: Path) -> int:
    total = 0
    try:
        for entry in path.rglob("*"):
            if entry.is_file() and not entry.is_symlink():
                try:
                    total += entry.stat().st_size
                except OSError:
                    continue
    except OSError:
        pass
    return total


def user_database_count(metadata: MetadataStore, owner_id: str | None) -> int:
    return len(metadata.list_databases(("user",), owner_id=owner_id))


def user_database_bytes(metadata: MetadataStore, owner_id: str | None) -> int:
    total = 0
    for record in metadata.list_databases(("user",), owner_id=owner_id):
        try:
            total += Path(record["path"]).stat().st_size
        except OSError:
            continue
    return total


def total_storage_bytes(settings: Settings) -> int:
    return directory_size(settings.data_directory)


def check_database_quota(
    metadata: MetadataStore,
    settings: Settings,
    owner_id: str | None,
    incoming_bytes: int = 0,
) -> None:
    """Raise 413 when a user or the app has reached storage limits."""
    if owner_id is None:
        return
    max_databases = settings.max_databases_per_user
    if max_databases > 0 and user_database_count(metadata, owner_id) >= max_databases:
        raise QueryLabError(
            413,
            f"Database limit reached ({max_databases}). Delete a database before creating another.",
        )
    max_bytes = settings.max_user_storage_bytes
    if max_bytes > 0 and user_database_bytes(metadata, owner_id) + incoming_bytes > max_bytes:
        raise QueryLabError(
            413,
            f"Storage quota exceeded: database storage is limited to {max_bytes:,} bytes per user.",
        )
    max_total = settings.max_total_storage_bytes
    if max_total > 0 and total_storage_bytes(settings) + incoming_bytes > max_total:
        raise QueryLabError(413, "The application's total storage limit has been reached.")
