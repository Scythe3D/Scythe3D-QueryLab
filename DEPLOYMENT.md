# QueryLab — Deployment & Operations

## Architecture

Single-container application: the FastAPI backend serves both `/api/*` and the
built React SPA (when `QUERYLAB_FRONTEND_DIST` points at a directory containing
`index.html`). All state lives under one data directory (`QUERYLAB_DATA_DIRECTORY`):

- `app.sqlite3` — users, sessions, saved queries, query history, exercise progress
- `databases/` — per-user SQLite databases (user-created, imported, installed samples)
- `samples/` — pristine read-only sample database templates
- `exercises/` — per-user exercise databases
- `backups/`, `temp/` — database backups and import staging

Sample databases are shared read-only templates; installed copies and all user
databases are scoped per account and resolved server-side — one user cannot
read or execute against another user's database files.

## Prerequisites

- Python 3.12+, Node.js 22+ (local development)
- Docker + Docker Compose, **or** a Fly.io account (`flyctl`)

## Local development

```bash
# Backend (port 8020)
cd backend
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8020

# Frontend (dev port 5175 proxies /api -> 127.0.0.1:8020; preview port 5176 -> 8021)
cd frontend
npm ci
npm run dev
```

## Environment variables

See `.env.example`. Key production settings:

| Variable | Purpose |
|---|---|
| `QUERYLAB_DATA_DIRECTORY` | Root for metadata DB and all user databases |
| `QUERYLAB_FRONTEND_DIST` | Built SPA directory served at `/` |
| `QUERYLAB_COOKIE_SECURE` | `true` behind HTTPS |
| `QUERYLAB_CORS_ORIGINS` | Comma-separated extra origins; empty = same-origin only |
| `QUERYLAB_QUERY_TIMEOUT_SECONDS` | Per-statement execution timeout |
| `QUERYLAB_MAX_RESULT_ROWS` / `QUERYLAB_MAX_RESULT_BYTES` | Result caps |
| `QUERYLAB_SESSION_TTL_DAYS` | Session lifetime (default 30) |
| `QUERYLAB_MAX_DATABASES_PER_USER` / `QUERYLAB_MAX_USER_STORAGE_BYTES` / `QUERYLAB_MAX_TOTAL_STORAGE_BYTES` | Storage quotas (0 disables) |
| `QUERYLAB_MAX_IMPORT_SIZE_BYTES` | Per-import file cap |
| `QUERYLAB_QUERY_RATE_LIMIT_PER_HOUR` / `QUERYLAB_DATABASE_RATE_LIMIT_PER_HOUR` / `QUERYLAB_AUTH_RATE_LIMIT` | Rate limits (0 disables) |
| `QUERYLAB_TMP_MAX_AGE_HOURS` / `QUERYLAB_BACKUP_MAX_AGE_DAYS` / `QUERYLAB_MAX_BACKUPS_PER_DATABASE` | Retention windows |

Maintenance: `python -m app.maintenance --cleanup [--dry-run] [--json]` from `backend/` runs the same idempotent retention job used in tests — schedule it with a systemd timer or cron.

No API keys or third-party secrets are required.

## Docker

```bash
docker build -t querylab .
docker run -p 8000:8000 -v querylab-data:/data \
  -e QUERYLAB_DATA_DIRECTORY=/data \
  -e QUERYLAB_FRONTEND_DIST=/app/frontend_dist \
  -e QUERYLAB_COOKIE_SECURE=true \
  querylab
```

Or `docker compose up -d --build`.

## Fly.io deployment

```bash
flyctl auth login
flyctl apps create scythe3d-querylab   # once
flyctl volumes create querylab_data --size 1 -r ord   # once
flyctl deploy --remote-only
```

Health check: `https://<app>.fly.dev/api/health`

## Backups

The entire workspace state is the `/data` volume. For a consistent backup,
stop writes briefly (or copy live — SQLite files are copy-safe):

```bash
flyctl ssh console -a scythe3d-querylab
cd /data && tar czf - app.sqlite3 databases samples exercises > /tmp/querylab-backup.tgz
flyctl ssh sftp get /tmp/querylab-backup.tgz ./querylab-backup.tgz -a scythe3d-querylab
```

Per-database backups are also available in-app (Backup button) and land in
`/data/backups/`.

## Logs & rollback

```bash
flyctl logs -a scythe3d-querylab
flyctl releases -a scythe3d-querylab
flyctl deploy --image <previous-image> -a scythe3d-querylab
```

## Security notes

- Passwords are PBKDF2-SHA256 hashed; sessions are random tokens stored hashed.
- Cookies are `HttpOnly`, `SameSite=Lax`, `Secure` in production.
- Auth endpoints are rate-limited; every database/query/history endpoint
  resolves the session user and only touches that user's records.
- SQL execution uses SQLite authorizer limits plus per-statement timeouts,
  row/byte caps, and read-only enforcement for sample/exercise databases.
  Write statements require explicit confirmation.
- Imported `.sqlite` files are validated before registration; imports are
  size-capped (500 MB) and staged in a temp dir that is always cleaned up.
- Remaining risk: queries run in-process — acceptable for a portfolio
  workload; the authorizer blocks `ATTACH`/virtual-table escapes, but a
  dedicated worker would be needed for hostile multi-tenant SQL at scale.

## Production hosting (serv00)

This app is served in production from a shared serv00.com account (free tier, no payment method) at `https://<login>.serv00.net/querylab/`. All three Scythe3D apps run inside one gateway process that mounts this backend under `/querylab`; see the `serv00-gateway` bundle README for the full setup, updates, and backup procedure. Persistent data lives under `~/scythe3d/data/` on the serv00 account.

The Docker/Fly.io instructions above remain valid alternative deployment paths.
