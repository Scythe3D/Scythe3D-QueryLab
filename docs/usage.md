# QueryLab usage

## Workspace

1. Open `http://127.0.0.1:5175`.
2. Select a sample or user database in the left sidebar, or create a new database.
3. Use tabs to keep multiple query drafts open.
4. Type SQL in the editor. `Ctrl+Enter` runs the active query, or only the selected text when a selection exists.
5. Use `Run selected` to execute highlighted SQL explicitly.
6. Use `Format`, `Explain plan`, `Save`, and `Export CSV` from the toolbar.
7. Review results in the lower panel and schema/history/saved queries/plans in the right panel.

Write statements on writable databases require clicking `Confirm and run`. Read-only sample and exercise databases reject writes automatically.

## Databases

- `New database` creates a blank user database or imports a selected `.sqlite`, `.sqlite3`, or `.db` file through an upload endpoint.
- Sample cards install deterministic fictional datasets on first use.
- Rename changes the display name without changing the SQLite file.
- Delete removes the database registry entry and deletes its managed file after confirmation.

## Results

- Preview tables show at most 500 rows.
- Column sorting and text filtering operate on the returned preview.
- `Export CSV` exports up to 5,000 rows and 4 MB of serialized row data with spreadsheet-safe quoting.
- NULL values display as `NULL`.
- Wide result sets can be scrolled horizontally.

## Saved queries and history

- `Save` prompts for a name and stores the current SQL with the selected database.
- Saved queries can be loaded, renamed, assigned to folders, rerun, edited in a tab, or deleted.
- History records successful and failed executions, duration, status, database, and timestamps.
- History can be filtered by database and searched by SQL text, database name, or status.
- History persists in the application metadata database.

## Learning exercises

1. Open `http://127.0.0.1:5175/learn` or choose `Learn SQL`.
2. Select an exercise.
3. Write SQL in the exercise editor.
4. Click `Check answer`.
5. Use `Hint` or `Reveal solution` if needed.
6. Progress is stored locally per exercise.

Exercises cover SELECT, WHERE, sorting, aggregates, GROUP BY/HAVING, joins, subqueries, CTEs, window functions, and set operations.

## Keyboard shortcuts

- `Ctrl+Enter`: run query.
- `Ctrl+S`: save current query.
- `Ctrl+/`: toggle SQL comment on selected text.
- `Tab`: indent selected SQL or accept an autocomplete suggestion.

## Common troubleshooting

- `Backend unavailable`: start `scripts\start-backend.bat` or `scripts\start-all.bat`.
- `Port already in use`: stop the conflicting process or use `scripts\stop-querylab.bat` for QueryLab ports.
- Query timeout: simplify the query or add filters/indexes where appropriate.
- Missing table: refresh the schema panel or confirm the selected database.
