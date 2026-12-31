"""Maintenance CLI: ``python -m app.maintenance --cleanup [--dry-run]``.

Runs the same idempotent cleanup used by tests, intended to be invoked by a
systemd timer on the host. Always exits 0 unless the job itself crashes;
cleanup decisions are logged.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys

from app.core.config import get_settings
from app.db.metadata import MetadataStore
from app.services.maintenance import run_cleanup


def main() -> int:
    parser = argparse.ArgumentParser(description="QueryLab maintenance jobs")
    parser.add_argument("--cleanup", action="store_true", help="run storage cleanup and retention")
    parser.add_argument("--dry-run", action="store_true", help="report what would be deleted without deleting")
    parser.add_argument("--json", action="store_true", help="emit machine-readable output")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = get_settings()
    metadata = MetadataStore(settings.data_directory / "app.sqlite3")

    if not args.cleanup:
        parser.print_help()
        return 2

    report = run_cleanup(settings, metadata, dry_run=args.dry_run)
    if args.json:
        print(json.dumps(report, indent=2, default=str))
    else:
        print(f"cleanup complete (dry_run={report['dry_run']}): {report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
