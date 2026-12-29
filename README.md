# Scythe3D QueryLab

QueryLab is a local-first SQL development and learning workspace for SQLite. It combines a database browser, SQL editor, query results table, execution plans, saved queries, persistent history, sample datasets, and progressive SQL exercises.

## Quick start on Windows

Install dependencies once:

```bat
scripts\install-dependencies.bat
```

Start the application:

```bat
scripts\start-all.bat
```

Open:

- Frontend: <http://127.0.0.1:5175>
- Backend health: <http://127.0.0.1:8020/api/health>

Stop QueryLab:

```bat
scripts\stop-querylab.bat
```

Check status:

```bat
scripts\status.bat
```

## Main features

- Create, import, rename, and delete local SQLite databases.
- Browse schemas, tables, views, columns, keys, indexes, and row counts.
- Install deterministic fictional sample databases.
- Edit SQL with syntax highlighting, autocomplete suggestions, tabs, formatting, and keyboard shortcuts.
- Execute the full query or selected SQL with a five-second interruptible timeout and bounded result previews.
- Review execution duration, row counts, errors, history, and EXPLAIN QUERY PLAN output.
- Save, rename, file into folders, rerun, edit, and delete queries.
- Export up to 5,000 result rows as safely quoted CSV.
- Complete ten progressive SQL exercises with result-based grading.
- Persist user databases, saved queries, history, and exercise progress locally.

## Safety model

QueryLab uses a SQLite authorizer so unrecognized SQL actions are denied, read-only databases reject write transactions, write-capable user databases require explicit confirmation, and the application metadata database cannot be selected or queried from SQL. Queries run on separate connections, are interrupted after five seconds, and previews are capped at 500 rows while query/export results are capped at 5,000 rows and 4 MB of serialized row data.

## Testing

Run backend tests:

```bat
scripts\test-backend.bat
```

Run frontend unit/type/lint/build checks:

```bat
scripts\test-frontend.bat
```

Run Playwright end-to-end tests in Microsoft Edge:

```bat
scripts\test-e2e.bat
```

The E2E suite uses isolated ports `8021` and `5176` and `backend\data-e2e` so it does not change normal application data. Remove that directory with `scripts\reset-local-data.bat` if desired.

## Documentation

- [Architecture](docs/architecture.md)
- [Usage](docs/usage.md)
- [Security and data integrity](docs/security-and-data-integrity.md)
- [Testing](docs/testing.md)
- [Limitations](docs/limitations.md)
- [Dependencies and cost](docs/dependencies-and-cost.md)
- [Development plan](DEVELOPMENT-PLAN.md)

## Data locations

Application data lives under `backend\data` by default:

- `backend\data\app.sqlite3` — saved queries, history, learning progress, and database registry.
- `backend\data\databases\` — user-created SQLite files.
- `backend\data\samples\` — generated sample SQLite files.
- `backend\data\exercises\` — generated exercise SQLite files.
- `backend\data\temp\` — staged upload/import files that are removed after processing.

Set `QUERYLAB_DATA_DIRECTORY` to relocate all QueryLab data.

## Accounts, security, and deployment

The app requires sign-in: visitors can use the instant demo workspace or create an account. All user data is isolated per account on the server. See [DEPLOYMENT.md](DEPLOYMENT.md) for production deployment, environment variables, backups, and operations.
