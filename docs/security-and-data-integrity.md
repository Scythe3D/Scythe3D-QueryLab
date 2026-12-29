# Security and data integrity

## Trust boundaries

QueryLab treats submitted SQL as untrusted input. The browser never opens SQLite files directly; all database access goes through FastAPI services.

## Execution controls

- A SQLite authorizer allows only recognized SQLite action codes: read, select, insert, update, delete, create index, create table, create temp table, create trigger, create view, create virtual table, and transaction operations.
- `ATTACH`, `DETACH`, `PRAGMA` changes, `REINDEX`, `VACUUM`, `ANALYZE`, savepoint, and unknown actions are denied.
- User databases are writable only after the frontend sends `confirm_write=true`; write queries return `confirmation_required` without confirmation.
- Sample, exercise, and application metadata databases are opened read-only and reject write transactions.
- Every execution uses a new connection and is interrupted after five seconds.
- Preview results are capped at 500 rows.
- Query/export results are capped at 5,000 rows and 4 MB of serialized row data.

## File boundaries

- Database IDs are generated UUIDs; user-supplied paths are never trusted.
- Database paths must resolve inside `backend\data\databases`, `backend\data\samples`, or `backend\data\exercises`.
- SQLite imports are uploaded through `/api/databases/import`, staged only in `backend\data\temp`, validated by header and `PRAGMA quick_check`, limited to 500 MB, and removed in `finally` blocks. The public create endpoint does not accept arbitrary filesystem paths.
- Deleting a database removes the registry entry first and then attempts file deletion.

## SQL safety

- Identifier validation permits only letters, numbers, underscore, and hyphen for API-supplied database names.
- Exercise solutions are never returned to the client until the client requests them explicitly.
- Application-generated SQL uses bound parameters where user values are interpolated into metadata queries.
- CSV export neutralizes spreadsheet formula prefixes and quotes commas, quotes, and newlines.
- Errors return bounded messages and do not expose filesystem paths or secrets.

## Honest limitations

- SQLite authorizer controls are strong for this local application but are not a substitute for OS-level isolation.
- A sufficiently creative SQL expression may consume CPU or memory before interruption; limits reduce but cannot eliminate all denial-of-service risk.
- QueryLab is intended for trusted local use, not multi-tenant or internet-facing deployment.
- No telemetry or external runtime calls are used.

## Data integrity

- User databases are ordinary SQLite files and can be backed up by copying `backend\data`.
- Metadata schema migrations are lightweight and versioned.
- Database registry cleanup removes missing files from listings.
- Sample generation is deterministic and recreates files if deleted.
