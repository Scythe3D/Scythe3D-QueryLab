"""Safe cleanup and retention jobs for QueryLab.

Idempotent, logged, dry-run capable. Never deletes databases referenced by
the metadata store, never touches temp uploads younger than the configured
age, and keeps the newest backups per database.
"""

from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.core.config import Settings
from app.db.metadata import MetadataStore
from app.services.quotas import directory_size

logger = logging.getLogger(__name__)

MANAGED_DIRS = ("databases", "samples", "exercises")
BACKUP_SUFFIX_MARKER = ".backup-"


def _managed_paths(metadata: MetadataStore) -> set[Path]:
    known: set[Path] = set()
    for kind in ("user", "sample", "exercise"):
        for record in metadata.list_databases((kind,)):
            try:
                known.add(Path(record["path"]).resolve())
            except OSError:
                continue
    return known


def cleanup_temp_files(settings: Settings, *, max_age_hours: float | None = None, dry_run: bool = False) -> dict:
    temp_dir = settings.data_directory / "temp"
    max_age = settings.tmp_max_age_hours if max_age_hours is None else max_age_hours
    cutoff = time.time() - max_age * 3600
    removed = []
    if temp_dir.is_dir():
        for entry in temp_dir.iterdir():
            if not entry.is_file():
                continue
            try:
                if entry.stat().st_mtime < cutoff:
                    removed.append(entry.name)
                    if not dry_run:
                        entry.unlink(missing_ok=True)
            except OSError:
                continue
    for name in removed:
        logger.info("cleanup temp file %s%s", name, " (dry-run)" if dry_run else "")
    return {"temp_files_removed": len(removed), "names": removed[:50]}


def cleanup_old_backups(settings: Settings, *, dry_run: bool = False) -> dict:
    """Delete backups older than backup_max_age_days and cap per-database count."""
    max_age_days = settings.backup_max_age_days
    max_per_db = settings.max_backups_per_database
    cutoff = time.time() - max_age_days * 86400 if max_age_days > 0 else None
    removed = []
    kept = 0
    for dirname in MANAGED_DIRS:
        root = settings.data_directory / dirname
        if not root.is_dir():
            continue
        groups: dict[str, list[Path]] = {}
        for entry in root.glob("*.backup-*.sqlite3"):
            stem = entry.name.split(BACKUP_SUFFIX_MARKER)[0]
            groups.setdefault(stem, []).append(entry)
        for stem, files in groups.items():
            files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            for index, path in enumerate(files):
                try:
                    stale = cutoff is not None and path.stat().st_mtime < cutoff
                except OSError:
                    continue
                if stale or (max_per_db > 0 and index >= max_per_db):
                    removed.append(path.name)
                    if not dry_run:
                        path.unlink(missing_ok=True)
                else:
                    kept += 1
    for name in removed:
        logger.info("cleanup backup %s%s", name, " (dry-run)" if dry_run else "")
    return {"backups_removed": len(removed), "backups_kept": kept, "names": removed[:50]}


def cleanup_orphaned_files(settings: Settings, metadata: MetadataStore, *, dry_run: bool = False) -> dict:
    """Delete *.sqlite3 files (and WAL/SHM/journal sidecars) with no metadata record."""
    known = _managed_paths(metadata)
    removed = []
    for dirname in MANAGED_DIRS:
        root = settings.data_directory / dirname
        if not root.is_dir():
            continue
        for entry in root.iterdir():
            if not entry.name.endswith(".sqlite3") or BACKUP_SUFFIX_MARKER in entry.name:
                continue
            try:
                resolved = entry.resolve()
            except OSError:
                continue
            if resolved in known:
                continue
            targets = [entry] + [
                root / f"{entry.name}{suffix}" for suffix in ("-wal", "-shm", "-journal")
            ]
            for target in targets:
                if target.exists():
                    removed.append(target.name)
                    if not dry_run:
                        target.unlink(missing_ok=True)
    for name in removed:
        logger.info("cleanup orphaned file %s%s", name, " (dry-run)" if dry_run else "")
    return {"orphaned_files_removed": len(removed), "names": removed[:50]}


def storage_report(settings: Settings, metadata: MetadataStore) -> dict:
    data_dir = settings.data_directory
    report = {
        "data_directory": str(data_dir),
        "data_bytes": directory_size(data_dir),
        "temp_bytes": directory_size(data_dir / "temp"),
        "databases_bytes": directory_size(data_dir / "databases"),
        "samples_bytes": directory_size(data_dir / "samples"),
        "exercises_bytes": directory_size(data_dir / "exercises"),
    }
    counts = {"user": 0, "sample": 0, "exercise": 0}
    for kind in counts:
        counts[kind] = len(metadata.list_databases((kind,)))
    report["databases"] = counts
    return report


def run_cleanup(settings: Settings, metadata: MetadataStore, *, dry_run: bool = False) -> dict:
    report = {
        "dry_run": dry_run,
        "temp": cleanup_temp_files(settings, dry_run=dry_run),
        "backups": cleanup_old_backups(settings, dry_run=dry_run),
        "orphans": cleanup_orphaned_files(settings, metadata, dry_run=dry_run),
        "storage": storage_report(settings, metadata),
    }
    logger.info("maintenance cleanup complete: %s", report)
    return report
