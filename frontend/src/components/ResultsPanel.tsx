import { useMemo, useState } from 'react'
import type { QueryResult } from '../types/api'
import { displayValue, formatBytes, formatDuration } from '../utils/sql'

interface Props {
  result: QueryResult | null
  loading: boolean
  error: unknown
  databaseId?: string | null
  onCopy: () => void
  onExport: () => void
  onExplain: () => void
}

function errorText(error: unknown): string {
  if (!error) return ''
  if (typeof error === 'string') return error
  if (error instanceof Error) return error.message
  if (typeof error === 'object' && error !== null && 'detail' in error) {
    const detail = (error as { detail: unknown }).detail
    if (typeof detail === 'string') return detail
    if (typeof detail === 'object' && detail !== null && 'message' in detail) return String((detail as { message: unknown }).message)
    return JSON.stringify(detail)
  }
  return String(error)
}

export default function ResultsPanel({ result, loading, error, onCopy, onExport, onExplain }: Props) {
  const [search, setSearch] = useState('')
  const [sortColumn, setSortColumn] = useState<string | null>(null)
  const [sortDirection, setSortDirection] = useState<'asc' | 'desc'>('asc')
  const [page, setPage] = useState(0)
  const pageSize = 100

  const filteredRows = useMemo(() => {
    if (!result) return []
    let rows = result.rows
    const query = search.trim().toLowerCase()
    if (query) {
      rows = rows.filter((row) => result.columns.some((column) => displayValue(row[column]).toLowerCase().includes(query)))
    }
    if (sortColumn) {
      rows = [...rows].sort((a, b) => {
        const left = displayValue(a[sortColumn]).toLowerCase()
        const right = displayValue(b[sortColumn]).toLowerCase()
        const comparison = left.localeCompare(right, undefined, { numeric: true })
        return sortDirection === 'asc' ? comparison : -comparison
      })
    }
    return rows
  }, [result, search, sortColumn, sortDirection])

  const pageRows = filteredRows.slice(page * pageSize, (page + 1) * pageSize)
  const pageCount = Math.max(1, Math.ceil(filteredRows.length / pageSize))

  function toggleSort(column: string) {
    if (sortColumn === column) setSortDirection((direction) => direction === 'asc' ? 'desc' : 'asc')
    else {
      setSortColumn(column)
      setSortDirection('asc')
    }
    setPage(0)
  }

  if (loading) return <section className="results-panel" aria-live="polite"><div className="loading">Executing query…</div></section>
  if (error) return <section className="results-panel"><div className="execution-banner"><div className="error-box">{errorText(error)}</div></div></section>
  if (!result) {
    return (
      <section className="results-panel">
        <div className="results-empty">
          <strong>No result yet</strong>
          <span>Run a query with Ctrl+Enter or the Run button. Results are capped for safe browser rendering.</span>
        </div>
      </section>
    )
  }

  const estimatedBytes = result.columns.length * Math.max(result.row_count, 1) * 32
  return (
    <section className="results-panel" aria-label="Query results">
      <div className="results-toolbar">
        <strong>{result.statement_type === 'query' ? `${result.row_count.toLocaleString()} rows` : `${result.changes.toLocaleString()} rows changed`}</strong>
        <span className="muted small">{formatDuration(result.duration_ms)} · {result.truncated ? 'Preview capped' : 'Complete fetched result'}</span>
        <span className="spacer" />
        <input className="input search-input" value={search} onChange={(event) => { setSearch(event.target.value); setPage(0) }} placeholder="Filter displayed rows" aria-label="Filter result rows" />
        <button className="button small" type="button" onClick={onCopy}>Copy</button>
        {result.statement_type === 'query' && <button className="button small" type="button" onClick={onExport}>Export CSV</button>}
        {result.statement_type === 'query' && <button className="button small ghost" type="button" onClick={onExplain}>Explain plan</button>}
      </div>
      {result.truncated && (
        <div className="execution-banner warning-box">
          SQLite produced more than {result.row_count.toLocaleString()} rows. Only the first {result.row_count.toLocaleString()} rows are shown; exports include the same bounded preview and are marked truncated.
        </div>
      )}
      <div className="results-meta">
        Displaying {pageRows.length.toLocaleString()} of {filteredRows.length.toLocaleString()} fetched rows{sortColumn ? ` · sorted by ${sortColumn} ${sortDirection}` : ''} · estimated payload {formatBytes(estimatedBytes)}
      </div>
      <div className="results-scroll">
        {result.columns.length === 0 ? (
          <div className="results-empty"><strong>Statement completed</strong><span>{result.changes.toLocaleString()} row change(s); no result columns returned.</span></div>
        ) : (
          <table className="data-table results-table">
            <thead>
              <tr>{result.columns.map((column, columnIndex) => <th key={column}><button className="button ghost small" type="button" onClick={() => toggleSort(column)}>{column}{sortColumn === column ? (sortDirection === 'asc' ? ' ↑' : ' ↓') : ''}</button>{result.column_types?.[columnIndex] && <span className="column-type">{result.column_types[columnIndex]}</span>}</th>)}</tr>
            </thead>
            <tbody>
              {pageRows.map((row, index) => (
                <tr key={index}>
                  {result.columns.map((column) => {
                    const value = row[column]
                    const isNull = value === null || value === undefined
                    return <td key={column} className={isNull ? 'null' : 'wrap'}>{isNull ? 'NULL' : displayValue(value)}</td>
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      {pageCount > 1 && (
        <div className="results-toolbar">
          <button className="button small" type="button" disabled={page === 0} onClick={() => setPage((value) => value - 1)}>Previous</button>
          <span className="muted small">Page {page + 1} of {pageCount}</span>
          <button className="button small" type="button" disabled={page + 1 >= pageCount} onClick={() => setPage((value) => value + 1)}>Next</button>
        </div>
      )}
    </section>
  )
}
