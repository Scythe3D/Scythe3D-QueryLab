# Testing

## Backend tests

Command:

```bat
scripts\test-backend.bat
```

Coverage includes:

- Health endpoint.
- User database creation, upload import, renaming, listing, and deletion.
- Sample database installation.
- Schema inspection.
- SELECT execution, preview limits, sorting metadata, and result shape.
- INSERT/UPDATE/DELETE confirmation flow.
- Read-only sample database write rejection.
- Forbidden SQL such as ATTACH and PRAGMA.
- Query history persistence.
- Saved query persistence.
- EXPLAIN QUERY PLAN.
- Exercise list/detail/grading/progress.

## Frontend tests

Command:

```bat
scripts\test-frontend.bat
```

This runs:

- `tsc --noEmit`
- ESLint
- Vitest unit/component tests
- Vite production build

Vitest coverage includes SQL utility behavior, results table rendering, CSV escaping, and component states.

## End-to-end tests

Command:

```bat
scripts\test-e2e.bat
```

Playwright launches:

- Backend on `127.0.0.1:8021` with `backend\data-e2e`.
- Frontend on `127.0.0.1:5176` proxying to the E2E backend.
- Microsoft Edge via Playwright's installed-channel support.

Covered workflows:

- Home navigation.
- Database creation.
- CREATE TABLE and INSERT with confirmation.
- SELECT results.
- EXPLAIN QUERY PLAN.
- Saving a query.
- History visibility.
- CSV download event.
- Completing a learning exercise.

## Manual verification checklist

1. Run `scripts\install-dependencies.bat`.
2. Run `scripts\start-all.bat`.
3. Open `http://127.0.0.1:5175`.
4. Install `Northwind Retail`.
5. Run `SELECT name FROM sqlite_schema WHERE type='table';`.
6. Run a write query and verify confirmation is required.
7. Save and rerun a query.
8. Check history after refresh.
9. Complete one exercise on `/learn`.
10. Export CSV and inspect quoting.
11. Run `scripts\stop-querylab.bat` and restart to verify persistence.

## CI notes

No external services are required. E2E tests use local ports and local data only.
