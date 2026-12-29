# QueryLab architecture

## Stack

- Frontend: React 18, TypeScript, Vite, React Router, CodeMirror SQL editing, Vitest, Testing Library, Playwright.
- Backend: Python 3.13, FastAPI, Pydantic, SQLite through the Python standard library.
- Storage: local SQLite files under `backend\data`.

## Request flow

1. The React app calls `/api/*` through the Vite development proxy.
2. FastAPI routes validate Pydantic request models and delegate to service modules.
3. Services own persistence, validation, query execution, sample generation, and exercise grading.
4. Results return as typed JSON with bounded rows and metadata.

## Backend modules

- `app/main.py` creates the FastAPI app, registers routes, and handles application errors.
- `app/api/routes` exposes health, database, query, and exercise endpoints.
- `app/services/databases.py` manages the application metadata database and user/sample database registry.
- `app/services/executor.py` owns SQLite connections, authorizer controls, query classification, row/byte/time limits, EXPLAIN QUERY PLAN, and CSV generation.
- `app/services/exercises.py` defines ten exercises, creates per-exercise databases, validates attempts, and records progress.
- `app/services/samples.py` generates deterministic fictional datasets.
- `app/db/metadata.py` defines and migrates the metadata schema.

## Frontend modules

- `src/App.tsx` and `src/layouts` provide routing and the shared application shell.
- `src/pages/HomePage.tsx` is the landing page.
- `src/pages/WorkspacePage.tsx` coordinates database selection, query tabs, execution, history, saved queries, schema browsing, plans, and export.
- `src/pages/LearnPage.tsx` coordinates exercises, editors, attempts, hints, solutions, and progress.
- `src/components/SqlEditor.tsx` wraps CodeMirror with SQL dialect support and autocomplete.
- `src/components/ResultsPanel.tsx` renders bounded result previews, sorting, filtering, row counts, and export actions.
- `src/services/api.ts` is the typed API client.
- `src/utils/sql.ts` contains SQL-aware formatting helpers, CSV escaping, identifier validation, and write-query detection.

## Storage separation

- Application metadata: `backend\data\app.sqlite3`.
- User database files: `backend\data\databases\*.sqlite3`.
- Sample database files: `backend\data\samples\*.sqlite3`.
- Exercise databases: `backend\data\exercises\ex-*.sqlite3`, generated on demand.
- Temporary imports: `backend\data\temp`, removed after success or failure.

## Design decisions

- SQLite is the primary engine because it is local, zero-cost, portable, and sufficient for realistic SQL practice.
- The backend, not the frontend, owns SQL parsing-sensitive actions and database access.
- The SQLite authorizer is used rather than relying only on first-keyword checks.
- Query previews are capped server-side; exports share the same bounded result cap.
- Exercise grading compares result rows rather than exact SQL text, while write statements are rejected.
- UI state is ephemeral; durable state is loaded from the backend so refreshes and restarts preserve it.
