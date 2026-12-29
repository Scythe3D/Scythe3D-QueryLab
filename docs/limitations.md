# Limitations

- QueryLab supports SQLite only. It does not emulate PostgreSQL, MySQL, SQL Server, or other dialects.
- SQL features are limited to what the installed SQLite version supports.
- Preview rendering is capped at 500 rows; query/export results are capped at 5,000 rows and 4 MB of serialized row data.
- Client-side sorting and filtering operate on the returned preview, not the full database result.
- Query timeout uses SQLite interruption and is best-effort for pathological queries.
- SQLite imports are limited to 500 MB and must have a valid SQLite header; CSV/JSON/spreadsheet imports are not supported.
- Result column types are inferred from returned non-NULL values because SQLite is dynamically typed; declared schema types remain available in the explorer.
- Exercise grading compares ordered result rows, so a semantically different ordering can fail even if the same rows are produced.
- The SQL editor provides practical SQLite-oriented suggestions, not a complete language server.
- EXPLAIN QUERY PLAN output is SQLite's plan, not a guaranteed performance prediction.
- QueryLab is designed for one local user, not concurrent multi-user access.
- Large databases are supported within local hardware limits, but no enterprise-scale performance is claimed.
- Browser downloads depend on the browser's download settings.
- E2E tests use Microsoft Edge because it is the installed Chromium-based browser on the development machine; Playwright can be configured for another browser if needed.
