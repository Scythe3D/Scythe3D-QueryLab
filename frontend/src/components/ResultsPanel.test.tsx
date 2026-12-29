import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import ResultsPanel from './ResultsPanel'
import type { QueryResult } from '../types/api'

const result: QueryResult = {
  columns: ['name', 'score'],
  rows: [
    { name: 'Beta', score: 20 },
    { name: 'Alpha', score: 10 },
    { name: 'Gamma', score: null },
  ],
  row_count: 3,
  truncated: false,
  changes: 0,
  duration_ms: 4.2,
  statement_type: 'query',
  sql: 'SELECT name, score FROM players',
}

function renderPanel(overrides: Partial<Parameters<typeof ResultsPanel>[0]> = {}) {
  return render(
    <ResultsPanel
      result={result}
      loading={false}
      error={null}
      databaseId="db"
      onCopy={vi.fn()}
      onExport={vi.fn()}
      onExplain={vi.fn()}
      {...overrides}
    />,
  )
}

describe('ResultsPanel', () => {
  it('renders columns, rows, nulls, timing, and actions', () => {
    renderPanel()
    expect(screen.getByText('name')).toBeInTheDocument()
    expect(screen.getByText('Alpha')).toBeInTheDocument()
    expect(screen.getAllByText('NULL').length).toBeGreaterThan(0)
    expect(screen.getByText(/3 rows/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Copy' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Export CSV' })).toBeInTheDocument()
  })

  it('filters displayed rows and sorts by a column', async () => {
    const user = userEvent.setup()
    renderPanel()
    await user.click(screen.getByRole('button', { name: /score/ }))
    const cells = screen.getAllByRole('cell').map((cell) => cell.textContent)
    expect(cells.indexOf('10')).toBeLessThan(cells.indexOf('20'))
    await user.type(screen.getByLabelText('Filter result rows'), 'alph')
    expect(screen.getByText('Alpha')).toBeInTheDocument()
    expect(screen.queryByText('Beta')).not.toBeInTheDocument()
  })

  it('shows errors and empty states', () => {
    const { rerender } = renderPanel({ result: null, error: 'bad sql' })
    expect(screen.getByText('bad sql')).toBeInTheDocument()
    rerender(
      <ResultsPanel result={null} loading={false} error={null} databaseId="db" onCopy={vi.fn()} onExport={vi.fn()} onExplain={vi.fn()} />,
    )
    expect(screen.getByText('No result yet')).toBeInTheDocument()
  })
})
