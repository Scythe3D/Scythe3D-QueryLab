import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { EditorView } from '@codemirror/view'
import { api, ApiError } from '../services/api'
import type { DatabaseInfo, ExplainResult, HistoryItem, QueryResult, SampleInfo, SavedQuery, SchemaResponse } from '../types/api'
import { formatSql } from '../utils/sql'
import DatabaseExplorer from '../components/DatabaseExplorer'
import ResultsPanel from '../components/ResultsPanel'
import SqlEditor from '../components/SqlEditor'
import WorkspaceSidePanel from '../components/WorkspaceSidePanel'
import type { QueryTab } from '../types/api'

const TABS_KEY = 'querylab.query-tabs.v1'
const ACTIVE_TAB_KEY = 'querylab.active-tab.v1'

function loadTabs(): QueryTab[] {
  try {
    const parsed = JSON.parse(localStorage.getItem(TABS_KEY) || '[]') as QueryTab[]
    return parsed.length ? parsed : [newTab('Untitled query', 'SELECT 1 AS ready;')]
  } catch {
    return [newTab('Untitled query', 'SELECT 1 AS ready;')]
  }
}

function newTab(name: string, sql = ''): QueryTab {
  return { id: crypto.randomUUID(), name, sql, dirty: false }
}

export default function WorkspacePage() {
  const [databases, setDatabases] = useState<DatabaseInfo[]>([])
  const [samples, setSamples] = useState<SampleInfo[]>([])
  const [selectedDatabaseId, setSelectedDatabaseId] = useState<string | null>(null)
  const [schema, setSchema] = useState<SchemaResponse | null>(null)
  const [schemaLoading, setSchemaLoading] = useState(false)
  const [tabs, setTabs] = useState<QueryTab[]>(loadTabs)
  const [activeTabId, setActiveTabId] = useState(() => localStorage.getItem(ACTIVE_TAB_KEY) || '')
  const [result, setResult] = useState<QueryResult | null>(null)
  const [executedSql, setExecutedSql] = useState('')
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [explain, setExplain] = useState<ExplainResult | null>(null)
  const [explainLoading, setExplainLoading] = useState(false)
  const [explainError, setExplainError] = useState<unknown>(null)
  const [saved, setSaved] = useState<SavedQuery[]>([])
  const [savedSearch, setSavedSearch] = useState('')
  const [historySearch, setHistorySearch] = useState('')
  const [history, setHistory] = useState<HistoryItem[]>([])
  const [message, setMessage] = useState('')
  const [pendingWrite, setPendingWrite] = useState<{ sql: string; error: unknown } | null>(null)
  const [createOpen, setCreateOpen] = useState(false)
  const [newName, setNewName] = useState('')
  const [importFile, setImportFile] = useState<File | null>(null)
  const [creating, setCreating] = useState(false)
  const editorViewRef = useRef<EditorView | null>(null)

  const activeTab = useMemo(() => tabs.find((tab) => tab.id === activeTabId) || tabs[0], [tabs, activeTabId])
  const selectedDatabase = databases.find((database) => database.id === selectedDatabaseId) || null

  const refreshDatabases = useCallback(async () => {
    const [dbs, sampleList] = await Promise.all([api.databases(), api.samples()])
    setDatabases(dbs)
    setSamples(sampleList)
    setSelectedDatabaseId((current) => current && dbs.some((db) => db.id === current) ? current : dbs[0]?.id || null)
  }, [])

  const refreshSaved = useCallback(async () => {
    setSaved(await api.savedQueries(savedSearch))
  }, [savedSearch])

  const refreshHistory = useCallback(async () => {
    setHistory(await api.history(selectedDatabaseId || undefined, 100))
  }, [selectedDatabaseId])

  const refreshSchema = useCallback(async () => {
    if (!selectedDatabaseId) {
      setSchema(null)
      return
    }
    setSchemaLoading(true)
    try {
      setSchema(await api.schema(selectedDatabaseId))
    } catch (loadError) {
      setSchema(null)
      setError(loadError)
    } finally {
      setSchemaLoading(false)
    }
  }, [selectedDatabaseId])

  useEffect(() => {
    void refreshDatabases().catch(setError)
  }, [refreshDatabases])

  useEffect(() => {
    void refreshSchema()
  }, [refreshSchema])

  useEffect(() => {
    void refreshSaved().catch(() => undefined)
  }, [refreshSaved])

  useEffect(() => {
    void refreshHistory().catch(() => undefined)
  }, [refreshHistory])

  useEffect(() => {
    localStorage.setItem(TABS_KEY, JSON.stringify(tabs))
  }, [tabs])

  useEffect(() => {
    if (activeTab) localStorage.setItem(ACTIVE_TAB_KEY, activeTab.id)
  }, [activeTab])

  function updateActiveSql(sql: string) {
    setTabs((current) => current.map((tab) => tab.id === activeTab?.id ? { ...tab, sql, dirty: true } : tab))
  }

  function addTab(name = `Query ${tabs.length + 1}`, sql = 'SELECT 1 AS ready;', saved?: { id: string; folder?: string }) {
    const tab = { ...newTab(name, sql), savedQueryId: saved?.id, folder: saved?.folder }
    setTabs((current) => [...current, tab])
    setActiveTabId(tab.id)
  }

  function closeTab(id: string) {
    setTabs((current) => {
      const next = current.filter((tab) => tab.id !== id)
      if (!next.length) return [newTab('Untitled query', '')]
      if (id === activeTabId) setActiveTabId(next[0].id)
      return next
    })
  }

  async function runSql(sql: string, confirmed = false) {
    if (!selectedDatabaseId) {
      setError('Select or create a database first.')
      return
    }
    if (!sql.trim()) {
      setError('Write a SQL statement to run.')
      return
    }
    setRunning(true)
    setError(null)
    setMessage('')
    setExplain(null)
    setExplainError(null)
    try {
      const response = await api.execute(selectedDatabaseId, sql, confirmed)
      setResult(response)
      setExecutedSql(response.sql || sql)
      setMessage(`${response.statement_type === 'query' ? `${response.row_count.toLocaleString()} rows` : `${response.changes.toLocaleString()} changes`} in ${response.duration_ms.toFixed(1)} ms`)
      await refreshHistory()
    } catch (runError) {
      if (runError instanceof ApiError && runError.status === 409 && typeof runError.detail === 'object' && runError.detail !== null && 'confirmation_required' in runError.detail) {
        setPendingWrite({ sql, error: runError })
      } else {
        setError(runError)
        setResult(null)
      }
      await refreshHistory()
    } finally {
      setRunning(false)
    }
  }

  function runActive() {
    if (activeTab) void runSql(activeTab.sql)
  }

  function selectedSql(): string {
    const view = editorViewRef.current
    const selection = view?.state.selection.main
    return selection && selection.from !== selection.to ? view.state.sliceDoc(selection.from, selection.to).trim() : ''
  }

  function runSelection(sql = selectedSql()) {
    if (sql) void runSql(sql)
    else setMessage('Select SQL text to run only the selection.')
  }

  function confirmWrite() {
    if (!pendingWrite) return
    const sql = pendingWrite.sql
    setPendingWrite(null)
    void runSql(sql, true)
  }

  async function explainActive() {
    const sql = executedSql || activeTab?.sql || ''
    if (!selectedDatabaseId || !sql.trim()) return
    setExplainLoading(true)
    setExplainError(null)
    try {
      setExplain(await api.explain(selectedDatabaseId, sql))
    } catch (loadError) {
      setExplainError(loadError)
    } finally {
      setExplainLoading(false)
    }
  }

  async function installSample(sampleId: string) {
    setError(null)
    try {
      const database = await api.installSample(sampleId)
      await refreshDatabases()
      setSelectedDatabaseId(database.id)
      setMessage(`Installed sample database “${database.name}”.`)
    } catch (installError) {
      setError(installError)
    }
  }

  async function createDatabase() {
    if (!newName.trim()) return
    setCreating(true)
    try {
      const database = importFile
        ? await api.importDatabase(newName.trim(), importFile)
        : await api.createDatabase(newName.trim())
      setCreateOpen(false)
      setNewName('')
      setImportFile(null)
      await refreshDatabases()
      setSelectedDatabaseId(database.id)
      setMessage(`${importFile ? 'Imported' : 'Created'} database “${database.name}”.`)
    } catch (createError) {
      setError(createError)
    } finally {
      setCreating(false)
    }
  }

  async function renameDatabase(database: DatabaseInfo) {
    const name = window.prompt('Rename database', database.name)
    if (!name?.trim() || name.trim() === database.name) return
    try {
      const renamed = await api.renameDatabase(database.id, name.trim())
      await refreshDatabases()
      setMessage(`Renamed database to “${renamed.name}”.`)
    } catch (renameError) {
      setError(renameError)
    }
  }

  async function deleteDatabase(id: string) {
    const database = databases.find((item) => item.id === id)
    if (!database || !window.confirm(`Delete user database “${database.name}” and its managed file? This cannot be undone.`)) return
    try {
      await api.deleteDatabase(id)
      await refreshDatabases()
      await refreshSchema()
      setMessage('Database deleted.')
    } catch (deleteError) {
      setError(deleteError)
    }
  }

  async function saveActive() {
    if (!activeTab?.sql.trim()) return
    const name = window.prompt('Name this saved query', activeTab.name)
    if (!name?.trim()) return
    try {
      const payload = { name: name.trim(), sql: activeTab.sql, database_id: selectedDatabaseId, folder: activeTab.folder || '' }
      const savedQuery = activeTab.savedQueryId
        ? await api.updateSavedQuery(activeTab.savedQueryId, payload)
        : await api.saveQuery(payload)
      setTabs((current) => current.map((tab) => tab.id === activeTab.id ? { ...tab, name: savedQuery.name, savedQueryId: savedQuery.id, folder: savedQuery.folder, dirty: false } : tab))
      await refreshSaved()
      setMessage('Query saved.')
    } catch (saveError) {
      setError(saveError)
    }
  }

  async function renameSaved(query: SavedQuery) {
    const name = window.prompt('Rename saved query', query.name)
    if (!name?.trim()) return
    try {
      await api.updateSavedQuery(query.id, { name: name.trim(), sql: query.sql, database_id: query.database_id || undefined, folder: query.folder })
      await refreshSaved()
    } catch (renameError) {
      setError(renameError)
    }
  }

  async function folderSaved(query: SavedQuery) {
    const folder = window.prompt('Folder for this saved query (leave blank for unfiled)', query.folder || '')
    if (folder === null) return
    try {
      await api.updateSavedQuery(query.id, { name: query.name, sql: query.sql, database_id: query.database_id || undefined, folder: folder.trim() })
      setTabs((current) => current.map((tab) => tab.savedQueryId === query.id ? { ...tab, folder: folder.trim() } : tab))
      await refreshSaved()
    } catch (folderError) {
      setError(folderError)
    }
  }

  async function deleteSaved(query: SavedQuery) {
    if (!window.confirm(`Delete saved query “${query.name}”?`)) return
    try {
      await api.deleteSavedQuery(query.id)
      await refreshSaved()
    } catch (deleteError) {
      setError(deleteError)
    }
  }

  function useSaved(query: SavedQuery) {
    addTab(query.name, query.sql, { id: query.id, folder: query.folder })
    if (query.database_id && databases.some((database) => database.id === query.database_id)) setSelectedDatabaseId(query.database_id)
  }

  function useHistory(sql: string) {
    addTab('History query', sql)
  }

  async function copyResults() {
    if (!result) return
    const text = result.columns.map((column) => column).join('\t') + '\n' + result.rows.map((row) => result.columns.map((column) => String(row[column] ?? '')).join('\t')).join('\n')
    await navigator.clipboard.writeText(text)
    setMessage('Result copied to clipboard.')
  }

  async function exportResults() {
    if (!selectedDatabaseId || !executedSql || !selectedDatabase) return
    try {
      const response = await fetch(api.exportCsvUrl(selectedDatabaseId, executedSql))
      if (!response.ok) {
        let detail: unknown = response.statusText
        try { detail = (await response.json()).detail ?? detail } catch { /* keep status text */ }
        throw new ApiError(response.status, detail)
      }
      const truncated = response.headers.get('x-querylab-truncated') === 'true'
      const blob = await response.blob()
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `${selectedDatabase.name.replace(/\s+/g, '-').toLowerCase()}-${truncated ? 'truncated-' : ''}results.csv`
      link.click()
      URL.revokeObjectURL(url)
      setMessage(truncated ? 'CSV export downloaded; the safety row/byte cap truncated the result.' : 'CSV export downloaded.')
    } catch (exportError) {
      setError(exportError)
    }
  }

  async function integrity() {
    if (!selectedDatabaseId) return
    try {
      const resultCheck = await api.integrity(selectedDatabaseId)
      setMessage(resultCheck.ok ? 'SQLite quick_check passed.' : `quick_check reported: ${resultCheck.messages.join('; ')}`)
    } catch (checkError) {
      setError(checkError)
    }
  }

  async function backup() {
    if (!selectedDatabaseId) return
    try {
      const backupResult = await api.backup(selectedDatabaseId)
      setMessage(`Backup created: ${backupResult.name}`)
    } catch (backupError) {
      setError(backupError)
    }
  }

  return (
    <div className="workspace-page">
      <DatabaseExplorer
        databases={databases}
        samples={samples}
        selectedId={selectedDatabaseId}
        schema={schema}
        loading={schemaLoading}
        onSelectDatabase={setSelectedDatabaseId}
        onInstallSample={(id) => void installSample(id)}
        onCreateDatabase={() => setCreateOpen(true)}
        onRenameDatabase={(database) => void renameDatabase(database)}
        onDeleteDatabase={(id) => void deleteDatabase(id)}
        onUseInEditor={(sql) => addTab('Table query', sql)}
        onRefresh={() => { void refreshDatabases(); void refreshSchema(); void refreshSaved(); void refreshHistory(); }}
      />

      <section className="workspace-center" aria-label="SQL workspace">
        <div className="query-tabs" role="tablist" aria-label="Query tabs">
          {tabs.map((tab) => (
            <div className={`query-tab${activeTab?.id === tab.id ? ' active' : ''}`} key={tab.id} role="tab" aria-selected={activeTab?.id === tab.id} onClick={() => setActiveTabId(tab.id)}>
              <span title={tab.sql}>{tab.name}{tab.dirty ? ' •' : ''}</span>
              <button type="button" aria-label={`Close ${tab.name}`} onClick={(event) => { event.stopPropagation(); closeTab(tab.id) }}>×</button>
            </div>
          ))}
          <button className="button ghost small" type="button" style={{ alignSelf: 'center', marginLeft: 6 }} onClick={() => addTab()}>+ Query</button>
        </div>

        <div className="workspace-toolbar">
          <button className="button primary" type="button" onClick={runActive} disabled={running || !selectedDatabaseId}>Run Ctrl+Enter</button>
          <button className="button" type="button" onClick={() => runSelection()} disabled={running || !selectedDatabaseId}>Run selected</button>
          <button className="button" type="button" onClick={() => activeTab && updateActiveSql(formatSql(activeTab.sql))} disabled={!activeTab}>Format</button>
          <button className="button" type="button" onClick={() => void saveActive()} disabled={!activeTab?.sql.trim()}>Save</button>
          <span className="spacer" />
          {selectedDatabase && <span className="badge user">{selectedDatabase.name}</span>}
          <button className="button small ghost" type="button" onClick={() => void integrity()} disabled={!selectedDatabaseId}>Integrity</button>
          <button className="button small ghost" type="button" onClick={() => void backup()} disabled={!selectedDatabaseId}>Backup</button>
        </div>

        {message && <div className="execution-banner success-box">{message}</div>}
        {pendingWrite && (
          <div className="execution-banner warning-box" role="alert">
            <strong>Write confirmation required.</strong> This statement can change the selected database.{' '}
            <button className="button small primary" type="button" onClick={confirmWrite}>Confirm and run</button>{' '}
            <button className="button small ghost" type="button" onClick={() => setPendingWrite(null)}>Cancel</button>
          </div>
        )}

        <SqlEditor
          value={activeTab?.sql || ''}
          onChange={updateActiveSql}
          schema={schema}
          onRun={runActive}
          onRunSelection={(sql) => void runSql(sql)}
          onSave={() => void saveActive()}
          onEditorReady={(view) => { editorViewRef.current = view }}
          ariaLabel="SQL editor"
          placeholder="SELECT * FROM table_name LIMIT 100;"
        />
        <div className="editor-statusbar">
          <span>{activeTab?.name || 'No query'}{activeTab?.dirty ? ' · unsaved changes' : ''}</span>
          <span>SQLite dialect · one statement · Ctrl+Enter to run</span>
        </div>

        <ResultsPanel
          result={result}
          loading={running}
          error={error}
          databaseId={selectedDatabaseId}
          onCopy={() => void copyResults()}
          onExport={exportResults}
          onExplain={() => void explainActive()}
        />
      </section>

      <WorkspaceSidePanel
        saved={saved}
        history={history}
        savedSearch={savedSearch}
        historySearch={historySearch}
        onHistorySearch={setHistorySearch}
        onSavedSearch={setSavedSearch}
        onUseSaved={useSaved}
        onRenameSaved={(query) => void renameSaved(query)}
        onFolderSaved={(query) => void folderSaved(query)}
        onDeleteSaved={(query) => void deleteSaved(query)}
        onUseHistory={useHistory}
        onClearHistory={() => void api.clearHistory(selectedDatabaseId || undefined).then(refreshHistory)}
        explain={explain}
        explainLoading={explainLoading}
        explainError={explainError}
      />

      {createOpen && (
        <div className="modal-backdrop" role="presentation" onClick={() => setCreateOpen(false)}>
          <div className="card card-pad modal" role="dialog" aria-modal="true" aria-labelledby="create-db-title" onClick={(event) => event.stopPropagation()}>
            <h2 id="create-db-title">Create database</h2>
            <div className="form-grid">
              <div className="field"><label htmlFor="db-name">Name</label><input id="db-name" className="input" value={newName} onChange={(event) => setNewName(event.target.value)} placeholder="Practice database" /></div>
              <div className="field"><label htmlFor="db-source">Import existing SQLite file (optional)</label><input id="db-source" className="input" type="file" accept=".sqlite,.sqlite3,.db" onChange={(event) => setImportFile(event.target.files?.[0] || null)} /></div>
              <p className="muted small">Imported files are uploaded to QueryLab-managed storage and validated before use; arbitrary local paths are not accepted.</p>
              <div className="toolbar">
                <button className="button primary" type="button" onClick={() => void createDatabase()} disabled={creating || !newName.trim()}>{creating ? 'Creating…' : 'Create'}</button>
                <button className="button ghost" type="button" onClick={() => setCreateOpen(false)}>Cancel</button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
