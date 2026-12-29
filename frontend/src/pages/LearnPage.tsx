import { useCallback, useEffect, useState } from 'react'
import { api } from '../services/api'
import type { Exercise, ExerciseDetail, ExerciseResult, SchemaResponse } from '../types/api'
import SqlEditor from '../components/SqlEditor'

export default function LearnPage() {
  const [exercises, setExercises] = useState<Exercise[]>([])
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [detail, setDetail] = useState<ExerciseDetail | null>(null)
  const [sql, setSql] = useState('')
  const [result, setResult] = useState<ExerciseResult | null>(null)
  const [solution, setSolution] = useState('')
  const [schema, setSchema] = useState<SchemaResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [evaluating, setEvaluating] = useState(false)
  const [error, setError] = useState<unknown>(null)

  const refreshExercises = useCallback(async () => {
    setExercises(await api.exercises())
  }, [])

  useEffect(() => {
    void refreshExercises().catch(setError)
  }, [refreshExercises])

  async function selectExercise(id: string) {
    setSelectedId(id)
    setLoading(true)
    setError(null)
    setResult(null)
    setSolution('')
    try {
      const exercise = await api.exercise(id)
      setDetail(exercise)
      setSql('')
      setSchema(exercise.schema || null)
    } catch (loadError) {
      setError(loadError)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (exercises.length && !selectedId) void selectExercise(exercises[0].id)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [exercises])

  async function evaluate() {
    if (!selectedId || !sql.trim()) return
    setEvaluating(true)
    setError(null)
    try {
      const evaluation = await api.evaluateExercise(selectedId, sql)
      setResult(evaluation)
      await refreshExercises()
    } catch (evaluateError) {
      setError(evaluateError)
    } finally {
      setEvaluating(false)
    }
  }

  async function revealSolution() {
    if (!selectedId) return
    try {
      const answer = await api.exerciseSolution(selectedId)
      setSolution(answer.solution_sql)
    } catch (solutionError) {
      setError(solutionError)
    }
  }

  async function resetProgress() {
    if (!window.confirm('Reset all exercise progress? Completed marks will be cleared.')) return
    await api.resetExerciseProgress()
    await refreshExercises()
    setResult(null)
  }

  const completed = exercises.filter((exercise) => exercise.progress?.status === 'completed').length

  return (
    <div className="page-inner">
      <section className="page-header">
        <div>
          <div className="eyebrow">Learn SQL</div>
          <h1>Progressive SQLite exercises</h1>
          <p>Each exercise runs against an isolated generated database. Evaluation compares the rows and columns your query actually returns with the intended result, not an exact SQL string.</p>
        </div>
        <div className="toolbar">
          <span className="badge success">{completed}/{exercises.length} complete</span>
          <button className="button small ghost" type="button" onClick={() => void resetProgress()}>Reset progress</button>
        </div>
      </section>

      <div className="learn-layout">
        <aside className="card card-pad" aria-label="Exercise list">
          <div className="section-title">Exercises</div>
          <div className="exercise-list">
            {exercises.map((exercise) => (
              <button key={exercise.id} className={`exercise-item${selectedId === exercise.id ? ' active' : ''}`} type="button" onClick={() => void selectExercise(exercise.id)}>
                <strong>{exercise.title}</strong>
                <small>{exercise.category} · {exercise.difficulty}</small>
                <div style={{ marginTop: 6 }}>
                  <span className={`badge ${exercise.progress?.status === 'completed' ? 'success' : exercise.progress?.status === 'in_progress' ? 'warning' : 'muted'}`}>{exercise.progress?.status?.replace('_', ' ') || 'not started'}</span>
                </div>
              </button>
            ))}
          </div>
        </aside>

        <section className="exercise-editor">
          {loading && <div className="card card-pad loading">Loading exercise…</div>}
          {!loading && detail && (
            <article className="card card-pad">
              <div className="exercise-meta">
                <span className="badge sample">{detail.category}</span>
                <span className="badge muted">{detail.difficulty}</span>
                <span className="badge user">{detail.sample_key} dataset</span>
                <span className="spacer" />
                <span className="badge muted">{detail.progress.attempts} attempt{detail.progress.attempts === 1 ? '' : 's'}</span>
              </div>
              <h2 style={{ margin: '12px 0 8px' }}>{detail.title}</h2>
              <p className="muted">{detail.instructions}</p>
              <ul className="hint-list">
                {detail.hints.map((hint) => <li key={hint}>{hint}</li>)}
              </ul>
              {detail.schema && <p className="muted small">Available tables: {detail.schema.tables.map((table) => table.name).join(', ')}</p>}

              <SqlEditor value={sql} onChange={setSql} schema={schema} onRun={() => void evaluate()} ariaLabel="Exercise SQL editor" placeholder="Write your SQLite query here…" />
              <div className="toolbar" style={{ marginTop: 10 }}>
                <button className="button primary" type="button" onClick={() => void evaluate()} disabled={evaluating || !sql.trim()}>{evaluating ? 'Evaluating…' : 'Check answer'}</button>
                <button className="button" type="button" onClick={() => void revealSolution()}>Reveal solution</button>
                <button className="button ghost" type="button" onClick={() => setSql('')}>Clear</button>
                <span className="spacer" />
                <span className="muted small">Ctrl+Enter evaluates</span>
              </div>

              {error ? <div className="error-box" style={{ marginTop: 12 }}>{String(error)}</div> : null}
              {result && (
                <div style={{ marginTop: 12 }}>
                  {result.passed ? <div className="success-box">{result.message}</div> : <div className="warning-box">{result.message}</div>}
                  {result.error ? <div className="error-box" style={{ marginTop: 8 }}>{typeof result.error === 'string' ? result.error : JSON.stringify(result.error)}</div> : null}
                  {!result.passed && result.expected_columns && result.actual_columns && (
                    <div className="result-compare" style={{ marginTop: 10 }}>
                      <div className="card card-pad">
                        <div className="section-title">Your columns</div>
                        <code>{result.actual_columns.join(', ')}</code>
                        <p className="muted small">Rows: {result.actual_row_count}</p>
                        <pre className="mono small" style={{ whiteSpace: 'pre-wrap' }}>{result.actual_preview?.map((row) => JSON.stringify(row)).join('\n')}</pre>
                      </div>
                      <div className="card card-pad">
                        <div className="section-title">Expected columns</div>
                        <code>{result.expected_columns.join(', ')}</code>
                        <p className="muted small">Rows: {result.expected_row_count}</p>
                        <pre className="mono small" style={{ whiteSpace: 'pre-wrap' }}>{result.expected_preview?.map((row) => JSON.stringify(row)).join('\n')}</pre>
                      </div>
                    </div>
                  )}
                </div>
              )}
              {solution && (
                <div className="card card-pad" style={{ marginTop: 12 }}>
                  <div className="section-title">Reference solution</div>
                  <pre className="mono" style={{ whiteSpace: 'pre-wrap' }}>{solution}</pre>
                </div>
              )}
            </article>
          )}
          {!loading && !detail && <div className="empty-state"><span>Select an exercise.</span></div>}
        </section>
      </div>
    </div>
  )
}
