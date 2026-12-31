# QueryLab

**Live demo:** https://querylab.scythe3d.hackclub.app
**Repository:** https://github.com/Scythe3D/Scythe3D-QueryLab

## 1. Overview

QueryLab is a SQL development and learning workspace for SQLite. Browse databases visually, write queries in a real editor, inspect results and query plans, save queries, and work through progressive SQL exercises — all in the browser.

## 2. Problem and purpose

Learning SQL usually means juggling a database GUI, a text editor, and a results pane. QueryLab unifies them: schema browsing, a CodeMirror SQL editor with SQLite dialect support, a results grid, execution plans, history, saved queries, sample datasets, and guided exercises in one local-first workspace.

## 3. Main features

- Database explorer: create/import databases, browse schemas, preview tables, run integrity checks, and download backups
- SQL editor with SQLite dialect awareness, selection-aware execution, and formatting
- Query execution with enforced limits: statement count, result rows/bytes, query timeout
- Results grid with type info, truncation indicators, CSV export, and EXPLAIN query plans
- Persistent query history and saved queries per user
- Sample databases (retail, library, sports, healthcare) installable in one click
- Progressive SQL learning exercises evaluated against isolated generated databases
- Multi-user accounts with strict per-user isolation of databases, queries, and history
- Per-user database count/storage quotas and configurable import size limits
- Per-user rate limits on query execution, database creation/import, and auth endpoints
- Automated cleanup (`python -m app.maintenance --cleanup`) for temp uploads, expired backups, and orphaned database files
- Request IDs, structured request logs, security headers, and Prometheus-format `/api/metrics` plus `/api/health/deep`
- Adversarial sandbox test suite covering ATTACH/DETACH/PRAGMA/LOAD bypass attempts, write-confirmation enforcement, timeouts, and cross-user isolation

## 4. Technology stack

- **Frontend:** React, TypeScript, Vite, CodeMirror
- **Backend:** FastAPI, SQLite (stdlib `sqlite3`), Pydantic settings
- **Auth:** cookie-session accounts (HttpOnly, Secure in production)
- **Tests:** pytest (backend), Vitest (frontend), Playwright (e2e)

## 5. Architecture

```text
frontend/   React SPA — workspace (editor + explorer + results), learn page
backend/    FastAPI app — REST API under /api
backend/app/db/        metadata store + per-database SQLite files
backend/app/services/  executor (sandboxed queries), databases, exercises, samples
```

Each user database is a real `.sqlite3` file under `backend/data/databases/`; app metadata lives in `backend/data/app.sqlite3`. Queries execute against the user's own file only — users can never reach another user's database file.

## 6. Repository structure

```text
backend/app/        FastAPI application (api routes, services, db layer)
backend/tests/      pytest suite (auth, queries, databases, exercises)
frontend/src/       React pages, editor/results/explorer components
frontend/tests/     Vitest + Playwright e2e tests
scripts/            Windows dev helpers
docs/               Documentation
DEPLOYMENT.md       Deployment guide and environment reference
Dockerfile          Container build
.github/workflows/  CI
```

## 7. Local setup

Requirements: Node.js 20+, Python 3.11+.

```bat
scripts\install-dependencies.bat
```

Or manually:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
cd ..\frontend
npm install
```

## 8. Environment variables

See `.env.example`. All optional for local development; prefix is `QUERYLAB_`:

- `QUERYLAB_DATA_DIRECTORY` — metadata + database files directory
- `QUERYLAB_BACKEND_HOST` / `QUERYLAB_BACKEND_PORT` — bind address/port
- `QUERYLAB_CORS_ORIGINS` — allowed origins
- `QUERYLAB_MAX_SQL_CHARS`, `QUERYLAB_MAX_RESULT_ROWS`, `QUERYLAB_MAX_RESULT_BYTES` — query/output caps
- `QUERYLAB_QUERY_TIMEOUT_SECONDS`, `QUERYLAB_MAX_SCHEMA_OBJECTS`, `QUERYLAB_MAX_PREVIEW_ROWS` — execution limits
- `QUERYLAB_HISTORY_LIMIT` — per-user history cap
- `QUERYLAB_MAX_DATABASES_PER_USER`, `QUERYLAB_MAX_USER_STORAGE_BYTES`, `QUERYLAB_MAX_TOTAL_STORAGE_BYTES` — storage quotas (0 disables)
- `QUERYLAB_MAX_IMPORT_SIZE_BYTES` — per-import file cap
- `QUERYLAB_TMP_MAX_AGE_HOURS`, `QUERYLAB_BACKUP_MAX_AGE_DAYS`, `QUERYLAB_MAX_BACKUPS_PER_DATABASE` — retention windows
- `QUERYLAB_QUERY_RATE_LIMIT_PER_HOUR`, `QUERYLAB_DATABASE_RATE_LIMIT_PER_HOUR`, `QUERYLAB_AUTH_RATE_LIMIT`, `QUERYLAB_AUTH_RATE_WINDOW_SECONDS` — rate limits (0 disables)
- `QUERYLAB_COOKIE_SECURE`, `QUERYLAB_SESSION_TTL_DAYS` — session hardening

No secrets are required or committed.

## 9. Running the application

```bat
scripts\start-all.bat
```

Or run backend (`uvicorn app.main:app`) and frontend (`npm run dev`) separately. The backend serves `frontend/dist` in production builds.

## 10. Running tests

```bat
scripts\test-backend.bat     :: pytest suite
cd frontend && npm test      :: Vitest
scripts\test-e2e.bat         :: Playwright e2e
```

## 11. Security and data handling

- Cookie-session auth with hashed passwords (PBKDF2-SHA256, 200k iterations); HttpOnly + Secure cookies in production
- Per-user isolation enforced in the metadata layer — database IDs are owner-scoped and files resolve only inside managed storage roots
- Query execution is constrained on two layers: a statement blocklist (`ATTACH`, `DETACH`, `VACUUM`, `PRAGMA`, `LOAD`, transaction control, multi-statements) plus a SQLite authorizer callback that denies attach/detach/pragma/extension actions and gates every write behind explicit user confirmation
- Read-only databases (samples, exercises) deny all write actions at the authorizer layer; user databases run confirmed writes inside a managed transaction with rollback on error
- Statement count, SQL length, result rows/bytes, and wall-clock timeout limits; per-user rate limits return HTTP 429 with `Retry-After`
- Imports are validated by SQLite header + `quick_check` and capped by `max_import_size_bytes`; per-user database count/byte quotas enforced before any file is written
- Database backups and temp uploads are bounded by retention settings; cleanup is idempotent, logged, and supports `--dry-run`
- Request IDs correlate logs; `/api/health`, `/api/health/deep`, `/api/metrics` (Prometheus text) expose uptime/storage/request counters without user data; security headers on all responses
- DDL requires explicit confirmation in the UI
- Known sandbox limitation: bare `REINDEX` does not invoke the SQLite authorizer and can run without confirmation — it rebuilds indexes only and cannot alter logical data
- Generic error responses; no internals exposed
- All data is local SQLite files — no external services

## 12. Live demo

https://querylab.scythe3d.hackclub.app — create a free account, install a sample database, and start querying.

## 13. Screenshots

![SQL workspace with results](docs/screenshots/workspace-query.png)
![Database explorer](docs/screenshots/workspace-empty.png)
![Learn SQL exercises](docs/screenshots/learn.png)

## 14. Known limitations

- SQLite only — no server databases (Postgres/MySQL) by design
- Queries are single-statement and time-bounded; very large result sets are truncated by configured caps
- In-memory rate limiting resets on restart; quotas persist because they are enforced against stored data
- Sample databases are shared read-only learning fixtures; personal databases are fully private
