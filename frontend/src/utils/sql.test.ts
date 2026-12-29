import { describe, expect, it } from 'vitest'
import { csvCell, displayValue, extractStatementUnderCursor, formatBytes, formatDuration, formatSql, rowsToCsv } from './sql'

describe('SQL utilities', () => {
  it('formats SQLite SQL without changing semantics', () => {
    const formatted = formatSql('select id,name from products where status = "active" order by name')
    expect(formatted.toLowerCase()).toContain('select')
    expect(formatted).toContain('FROM')
    expect(formatted).toContain('WHERE')
  })

  it('extracts the statement around the cursor', () => {
    const sql = 'SELECT 1;\nSELECT * FROM products WHERE id = 2;'
    const extracted = extractStatementUnderCursor(sql, sql.length - 2)
    expect(extracted.sql).toContain('products')
    expect(extracted.sql).not.toContain('SELECT 1')
  })

  it('renders NULL and structured values clearly', () => {
    expect(displayValue(null)).toBe('NULL')
    expect(displayValue({ type: 'blob', bytes: 3 })).toBe('{"type":"blob","bytes":3}')
    expect(csvCell('=cmd')).toBe("'=cmd")
    expect(csvCell('plain')).toBe('plain')
  })

  it('creates CSV with quoted cells and CRLF endings', () => {
    const csv = rowsToCsv(['name', 'note'], [{ name: 'Alpha', note: 'line\nbreak' }])
    expect(csv).toBe('name,note\r\nAlpha,"line\nbreak"')
  })

  it('formats bytes and duration for display', () => {
    expect(formatBytes(512)).toBe('512 B')
    expect(formatBytes(2048)).toBe('2.0 KB')
    expect(formatDuration(0.2)).toBe('<1 ms')
    expect(formatDuration(1234)).toBe('1.23 s')
  })
})
