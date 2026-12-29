# Dependencies and cost

QueryLab has a strict $0 runtime and development cost. No paid APIs, subscriptions, hosted services, telemetry, or required accounts are used.

## Backend Python dependencies

From `backend\requirements.txt`:

- `fastapi` — MIT license.
- `uvicorn[standard]` — BSD-3-Clause license.
- `pydantic` — MIT license.
- `pydantic-settings` — MIT license.

Development dependency in `backend\requirements-dev.txt`:

- `pytest` — MIT license.
- `httpx` — BSD-3-Clause license, used by FastAPI TestClient.

## Frontend dependencies

Runtime dependencies in `frontend\package.json`:

- `react`, `react-dom` — MIT license.
- `react-router-dom` — MIT license.
- `@uiw/react-codemirror` — MIT license.
- `@codemirror/*` packages — MIT license.
- `sql-formatter` — MIT license.

Development dependencies include Vite, Vitest, TypeScript, ESLint, Testing Library, jsdom, and Playwright. These are permissively licensed open-source packages and are used only for development/testing.

## Data and content

All sample datasets are fictional and generated locally. No external dataset download or license-dependent content is required.

## Runtime cost

After dependency installation, QueryLab operates entirely on localhost with no internet connection, cloud database, paid API, or telemetry.
