# QueryLab Development Plan

Date: 2026-12-28
Status: In progress — implementation is proceeding continuously through all milestones.

## Inspection summary

- `Scythe3D-QueryLab` was empty before this plan.
- `Scythe3DPortfolio/planning/PROJECT-SPECIFICATIONS.md`, `DESIGN-SYSTEM.md`, and `DEPENDENCY-COST-AUDIT.md` were read as authoritative portfolio guidance.
- DataGuard and PipelineLab were inspected read-only for architecture, security, script, and testing conventions. Neither project will be modified.
- An older vanilla QueryLab prototype exists under `Scythe3DPortfolio/querylab`; it is a specification/reference only. This project will use React, TypeScript, Vite, CodeMirror, FastAPI, SQLite, and persistent metadata/history.
- Python 3.13.17 is installed at `%LOCALAPPDATA%\Programs\Python\Python313\python.exe`; Node.js v26.15.1/npm 11.21.3 are installed at `C:\Program Files\nodejs` but are not on PATH.

## Architecture decision

- Frontend: React 18, TypeScript, Vite, React Router, CodeMirror 6 SQL editing, sql-formatter, Vitest, ESLint, Playwright.
- Backend: Python 3.13, FastAPI, Uvicorn, Pydantic settings, SQLite via `sqlite3`/SQLAlchemy-free layered services. SQLite is the product domain; application metadata is also SQLite but stored separately and never exposed to user SQL.
- Storage layout: `backend/data/app.sqlite3` for metadata, saved queries, history, exercise progress, and database registry; `backend/data/databases/*.sqlite3` for managed user/sample/exercise databases; generated exercise databases under `backend/data/exercises/`.
- Ports: backend `127.0.0.1:8020`, frontend `127.0.0.1:5175`.
- Design: graphite workspace with electric cyan accent, system UI sans, monospace SQL/results, local assets only.

## Milestones

### Milestone 1 — Foundation and database management

- Project scaffold, typed API client, app shell, design system.
- Database registry, create/open/select managed databases, sample database generation.
- Explorer with tables/views, columns, types, keys, indexes, relationships, row counts, preview, refresh/search.
- Health endpoint, persistence, Windows scripts, initial docs.

### Milestone 2 — SQL workspace and learning

- CodeMirror SQL editor with highlighting, line numbers, schema-aware autocomplete, formatting, tabs, keyboard shortcuts.
- Query execution with authorizer-based write detection, confirmation for writes, transactions, timing, errors, row caps.
- Result grid with sorting/search/filtering, pagination/virtualized bounded rendering, copy, CSV export, NULL display.
- Saved queries, query history, EXPLAIN QUERY_PLAN analysis.
- Ten progressive SQL exercises, result-based evaluation, progress persistence, solution reveal.

### Milestone 3 — Hardening and release

- Security review: path/registry enforcement, SQL statement limits, blocked SQLite authorizer actions, progress-handler timeouts, bounded results/exports, CSV formula protection.
- Backend pytest suite, frontend Vitest/ESLint/typecheck/build, Playwright E2E.
- Documentation, Windows install/start/stop/health/test scripts, performance checks, final report.

## Engineering rules

- No paid APIs, cloud services, telemetry, accounts, or runtime internet requirements.
- Do not modify DataGuard, PipelineLab, or portfolio reference projects.
- Every visible control must function; no placeholder interactions.
- Test real workflows and fix failures before release.
