import { format } from 'sql-formatter'

export const SQL_KEYWORDS = [
  'SELECT', 'FROM', 'WHERE', 'GROUP BY', 'ORDER BY', 'HAVING', 'LIMIT', 'OFFSET',
  'JOIN', 'INNER JOIN', 'LEFT JOIN', 'LEFT OUTER JOIN', 'RIGHT JOIN', 'FULL JOIN',
  'ON', 'AS', 'AND', 'OR', 'NOT', 'NULL', 'IN', 'IS', 'BETWEEN', 'LIKE', 'EXISTS',
  'CASE', 'WHEN', 'THEN', 'ELSE', 'END', 'WITH', 'UNION', 'UNION ALL', 'INTERSECT',
  'EXCEPT', 'INSERT INTO', 'VALUES', 'UPDATE', 'SET', 'DELETE FROM', 'CREATE TABLE',
  'ALTER TABLE', 'DROP TABLE', 'CREATE INDEX', 'EXPLAIN QUERY PLAN', 'RETURNING',
  'COUNT', 'SUM', 'AVG', 'MIN', 'MAX', 'COALESCE', 'NULLIF', 'DISTINCT', 'ALL',
  'OVER', 'PARTITION BY', 'ROW_NUMBER', 'RANK', 'DENSE_RANK', 'LAG', 'LEAD',
]

export function formatSql(sql: string): string {
  try {
    return format(sql, {
      language: 'sqlite',
      keywordCase: 'upper',
      indentStyle: 'standard',
      linesBetweenQueries: 1,
    })
  } catch {
    return sql
  }
}

export function extractStatementUnderCursor(sql: string, cursorOffset: number): { sql: string; start: number; end: number } {
  const before = sql.slice(0, cursorOffset)
  const starts = [...before.matchAll(/(?:^|;)\s*(SELECT|WITH|INSERT|UPDATE|DELETE|CREATE|ALTER|DROP)\b/gi)]
  const startMatch = starts[starts.length - 1]
  const start = startMatch ? (startMatch.index ?? 0) + (startMatch[0].startsWith(';') ? 1 : 0) : 0
  const rest = sql.slice(start)
  const endMatch = /;\s*(?=(?:SELECT|WITH|INSERT|UPDATE|DELETE|CREATE|ALTER|DROP)\b)/i.exec(rest)
  const end = endMatch ? start + endMatch.index : sql.length
  return { sql: sql.slice(start, end).trim(), start, end }
}

export function quoteIdentifier(identifier: string): string {
  return `"${identifier.replaceAll('"', '""')}"`
}

export function displayValue(value: unknown): string {
  if (value === null || value === undefined) return 'NULL'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

export function csvCell(value: unknown): string {
  let text = displayValue(value)
  if (typeof value === 'string' && ['=', '+', '-', '@', '\t', '\r'].some((prefix) => value.startsWith(prefix))) text = `'${text}`
  return /[",\n\r]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text
}

export function rowsToCsv(columns: string[], rows: Record<string, unknown>[]): string {
  const lines = [columns.map(csvCell).join(',')]
  for (const row of rows) lines.push(columns.map((column) => csvCell(row[column])).join(','))
  return lines.join('\r\n')
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export function formatDuration(ms: number): string {
  if (ms < 1) return '<1 ms'
  if (ms < 1000) return `${ms.toFixed(ms < 10 ? 1 : 0)} ms`
  return `${(ms / 1000).toFixed(2)} s`
}
