import { useMemo, useState } from 'react'
import type { DatabaseInfo, PreviewResult, SampleInfo, SchemaResponse, TableSchema } from '../types/api'
import { api } from '../services/api'
import { displayValue, formatBytes, quoteIdentifier } from '../utils/sql'

interface Props {
  databases: DatabaseInfo[]
  samples: SampleInfo[]
  selectedId: string | null
  schema: SchemaResponse | null
  loading: boolean
  onSelectDatabase: (id: string) => void
  onInstallSample: (id: string) => void
  onCreateDatabase: () => void
  onRenameDatabase: (database: DatabaseInfo) => void
  onDeleteDatabase: (id: string) => void
  onUseInEditor: (table: string) => void
  onRefresh: () => void
}

export default function DatabaseExplorer(props: Props) {
  const [search, setSearch] = useState('')
  const [selectedTable, setSelectedTable] = useState<string | null>(null)
  const [preview, setPreview] = useState<PreviewResult | null>(null)
  const [previewError, setPreviewError] = useState('')
  const [detailTable, setDetailTable] = useState<TableSchema | null>(null)
  const selectedDatabase = props.databases.find((database) => database.id === props.selectedId) || null

  const filteredTables = useMemo(() => {
    if (!props.schema) return []
    const query = search.trim().toLowerCase()
    return props.schema.tables.filter((table) => !query || table.name.toLowerCase().includes(query))
  }, [props.schema, search])

  async function loadPreview(table: string) {
    if (!props.selectedId) return
    setSelectedTable(table)
    setDetailTable(props.schema?.tables.find((item) => item.name === table) ?? null)
    setPreview(null)
    setPreviewError('')
    try {
      setPreview(await api.preview(props.selectedId, table, 100))
    } catch (error) {
      setPreviewError(error instanceof Error ? error.message : 'Could not load preview')
    }
  }

  return (
    <aside className="workspace-left" aria-label="Database explorer">
      <section className="explorer-section">
        <div className="section-title">Databases</div>
        <div className="database-picker">
          {props.databases.map((database) => (
            <div key={database.id} className={`database-card${database.id === props.selectedId ? ' active' : ''}`}>
              <button className="database-card-select" type="button" onClick={() => props.onSelectDatabase(database.id)}>
                <strong>{database.name}</strong>
                <small>{database.kind === 'sample' ? 'Sample database' : 'User database'} · {formatBytes(database.bytes)}</small>
              </button>
              <div className="database-card-actions">
                <button className="button small ghost" type="button" onClick={() => props.onRenameDatabase(database)}>Rename</button>
                {database.kind === 'user' && (
                  <button className="button small danger" type="button" onClick={() => props.onDeleteDatabase(database.id)}>Delete</button>
                )}
              </div>
            </div>
          ))}
          {props.databases.length === 0 && <div className="empty-state"><span>Create or install a database to begin.</span></div>}
        </div>
        <div className="toolbar">
          <button className="button small" type="button" onClick={props.onCreateDatabase}>New database</button>
          <button className="button small ghost" type="button" onClick={props.onRefresh} disabled={props.loading}>Refresh</button>
        </div>
      </section>

      <section className="explorer-section">
        <div className="section-title">Sample datasets</div>
        <div className="object-list">
          {props.samples.map((sample) => (
            <button key={sample.id} className="object-item" type="button" onClick={() => props.onInstallSample(sample.id)}>
              <span className="object-icon">DB</span>
              <span className="object-name">{sample.name}</span>
              <span className="object-meta">{sample.installed ? 'installed' : 'install'}</span>
            </button>
          ))}
        </div>
      </section>

      <section className="explorer-section">
        <div className="section-title">Schema</div>
        <input
          className="input search-input"
          style={{ width: '100%', marginBottom: 8 }}
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Search tables and views"
          aria-label="Search schema"
        />
        {props.loading && <div className="loading">Loading schema…</div>}
        {!props.loading && !props.schema && <div className="empty-state"><span>Select a database.</span></div>}
        <div className="object-list">
          {filteredTables.map((table) => (
            <button
              key={table.name}
              className={`object-item${selectedTable === table.name ? ' active' : ''}`}
              type="button"
              onClick={() => loadPreview(table.name)}
            >
              <span className="object-icon">{table.type === 'view' ? 'VW' : 'TB'}</span>
              <span className="object-name">{table.name}</span>
              <span className="object-meta">{table.row_count ?? '—'}</span>
            </button>
          ))}
        </div>
        {props.schema?.truncated && <p className="muted small">Schema display is capped at 500 objects.</p>}
      </section>

      {detailTable && (
        <section className="schema-details" aria-label="Table details">
          <div className="section-title">{detailTable.name}</div>
          <table className="schema-columns">
            <thead><tr><th>Column</th><th>Type</th><th>Key</th></tr></thead>
            <tbody>
              {detailTable.columns.map((column) => (
                <tr key={column.cid}>
                  <td className="mono">{column.name}</td>
                  <td>{column.type || 'ANY'}</td>
                  <td>{column.pk ? `PK${column.pk > 1 ? ` ${column.pk}` : ''}` : ''}{detailTable.foreign_keys.some((fk) => fk.from === column.name) ? ' FK' : ''}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {detailTable.foreign_keys.length > 0 && (
            <div className="relation-list" style={{ marginTop: 10 }}>
              <strong>Relationships</strong>
              {detailTable.foreign_keys.map((fk) => (
                <span key={`${fk.id}-${fk.seq}`}><code>{fk.from}</code> → <code>{fk.table}.{fk.to}</code></span>
              ))}
            </div>
          )}
          {detailTable.indexes.length > 0 && (
            <div className="relation-list" style={{ marginTop: 10 }}>
              <strong>Indexes</strong>
              {detailTable.indexes.map((index) => (
                <span key={index.seq}>{index.name}{index.unique ? ' · unique' : ''}</span>
              ))}
            </div>
          )}
          <div className="toolbar" style={{ marginTop: 10 }}>
            <button className="button small" type="button" onClick={() => props.onUseInEditor(`SELECT * FROM ${detailTable.name} LIMIT 100;`)}>Use in editor</button>
            {props.selectedId && selectedDatabase?.kind === 'user' && detailTable.type === 'table' && (
              <button className="button small danger" type="button" onClick={() => { if (window.confirm(`Delete user table "${detailTable.name}"? This cannot be undone.`)) void api.execute(props.selectedId!, `DROP TABLE ${quoteIdentifier(detailTable.name)};`, true).then(() => props.onRefresh()) }}>Drop table</button>
            )}
          </div>
        </section>
      )}

      {preview && (
        <section className="schema-details" aria-label="Table preview">
          <div className="section-title">Preview · {preview.table}</div>
          <div className="table-wrap" style={{ maxHeight: 260 }}>
            <table className="data-table">
              <thead><tr>{preview.columns.map((column) => <th key={column}>{column}</th>)}</tr></thead>
              <tbody>
                {preview.rows.map((row, rowIndex) => (
                  <tr key={rowIndex}>{preview.columns.map((column) => <td key={column}>{displayValue(row[column])}</td>)}</tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted small">Showing {preview.row_count} preview rows{preview.truncated ? ' (truncated)' : ''}.</p>
        </section>
      )}
      {previewError && <div className="error-box" style={{ marginTop: 10 }}>{previewError}</div>}
    </aside>
  )
}
