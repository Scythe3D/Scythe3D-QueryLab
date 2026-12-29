import { useState } from 'react'
import type { ExplainResult, HistoryItem, SavedQuery } from '../types/api'
import { displayValue, formatDuration } from '../utils/sql'

interface Props {
  saved: SavedQuery[]
  history: HistoryItem[]
  savedSearch: string
  historySearch: string
  onHistorySearch: (value: string) => void
  onSavedSearch: (value: string) => void
  onUseSaved: (query: SavedQuery) => void
  onRenameSaved: (query: SavedQuery) => void
  onFolderSaved: (query: SavedQuery) => void
  onDeleteSaved: (query: SavedQuery) => void
  onUseHistory: (sql: string) => void
  onClearHistory: () => void
  explain: ExplainResult | null
  explainLoading: boolean
  explainError: unknown
}

export default function WorkspaceSidePanel(props: Props) {
  const [tab, setTab] = useState<'saved' | 'history' | 'plan'>('saved')
  const historyQuery = props.historySearch.trim().toLowerCase()
  const filteredHistory = props.history.filter((item) => !historyQuery || item.sql.toLowerCase().includes(historyQuery) || item.database_name.toLowerCase().includes(historyQuery) || item.status.toLowerCase().includes(historyQuery))

  return (
    <aside className="workspace-right" aria-label="Saved queries, history, and query plan">
      <div className="side-tabs" role="tablist">
        <button className={`side-tab${tab === 'saved' ? ' active' : ''}`} onClick={() => setTab('saved')} role="tab" aria-selected={tab === 'saved'}>Saved</button>
        <button className={`side-tab${tab === 'history' ? ' active' : ''}`} onClick={() => setTab('history')} role="tab" aria-selected={tab === 'history'}>History</button>
        <button className={`side-tab${tab === 'plan' ? ' active' : ''}`} onClick={() => setTab('plan')} role="tab" aria-selected={tab === 'plan'}>Plan</button>
      </div>

      {tab === 'saved' && (
        <div className="side-panel">
          <input className="input search-input" style={{ width: '100%' }} value={props.savedSearch} onChange={(event) => props.onSavedSearch(event.target.value)} placeholder="Search saved queries" aria-label="Search saved queries" />
          {props.saved.map((query) => (
            <article className="saved-item" key={query.id}>
              <strong>{query.name}</strong>
              {query.folder && <span className="badge muted">{query.folder}</span>}
              <pre>{query.sql}</pre>
              <div className="item-actions">
                <button className="button small" type="button" onClick={() => props.onUseSaved(query)}>Use</button>
                <button className="button small ghost" type="button" onClick={() => props.onRenameSaved(query)}>Rename</button>
                <button className="button small ghost" type="button" onClick={() => props.onFolderSaved(query)}>Folder</button>
                <button className="button small danger" type="button" onClick={() => props.onDeleteSaved(query)}>Delete</button>
              </div>
            </article>
          ))}
          {props.saved.length === 0 && <div className="empty-state"><span>No saved queries yet.</span></div>}
        </div>
      )}

      {tab === 'history' && (
        <div className="side-panel">
          <input className="input search-input" style={{ width: '100%' }} value={props.historySearch} onChange={(event) => props.onHistorySearch(event.target.value)} placeholder="Search history" aria-label="Search query history" />
          <div className="toolbar">
            <span className="muted small">Recent executions</span>
            <span className="spacer" />
            <button className="button small ghost" type="button" onClick={props.onClearHistory}>Clear</button>
          </div>
          {filteredHistory.map((item) => (
            <button className="history-item" key={item.id} type="button" onClick={() => props.onUseHistory(item.sql)}>
              <strong>{item.database_name || 'Unknown database'}</strong>
              <span className="badge muted">{item.status}</span> <span className="muted small">{formatDuration(item.duration_ms)} · {item.row_count} rows</span>
              <pre>{item.sql}</pre>
              {item.message && <pre>{item.message}</pre>}
            </button>
          ))}
          {filteredHistory.length === 0 && <div className="empty-state"><span>{props.history.length ? 'No history matches that search.' : 'No query history yet.'}</span></div>}
        </div>
      )}

      {tab === 'plan' && (
        <div className="side-panel">
          {props.explainLoading && <div className="loading">Running EXPLAIN QUERY PLAN…</div>}
          {props.explainError ? <div className="error-box">{String(props.explainError)}</div> : null}
          {props.explain && !props.explainLoading && (
            <>
              <div className="success-box">{props.explain.summary.summary}</div>
              <div className="toolbar">
                <span className="badge sample">{props.explain.summary.scan_count} scans</span>
                <span className="badge success">{props.explain.summary.search_count} index searches</span>
                <span className="badge muted">{props.explain.summary.sort_or_temp_btree_count} sorts/temp b-trees</span>
              </div>
              <ul className="hint-list">
                {props.explain.summary.notes.map((note) => <li key={note}>{note}</li>)}
              </ul>
              <div className="table-wrap" style={{ maxHeight: 420 }}>
                <table className="data-table">
                  <thead><tr><th>#</th><th>Parent</th><th>Not used</th><th>Detail</th></tr></thead>
                  <tbody>
                    {props.explain.rows.map((row, index) => (
                      <tr key={index}>
                        <td>{displayValue(row.id)}</td>
                        <td>{displayValue(row.parent)}</td>
                        <td>{displayValue(row.notused)}</td>
                        <td className="wrap">{displayValue(row.detail)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
          {!props.explain && !props.explainLoading && !props.explainError && <div className="empty-state"><span>Run Explain plan from the results toolbar.</span></div>}
        </div>
      )}
    </aside>
  )
}
