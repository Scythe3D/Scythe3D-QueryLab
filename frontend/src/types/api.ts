export interface AuthUser {
  id: string
  username: string
  is_guest: boolean
}

export interface DatabaseInfo {
  id: string
  name: string
  kind: 'user' | 'sample' | 'exercise'
  sample_key: string | null
  created_at: string
  updated_at: string
  bytes: number
  sample?: SampleInfo
}

export interface SampleInfo {
  id: string
  name: string
  description: string
  license: string
  installed?: boolean
  database_id?: string | null
}

export interface ColumnInfo {
  cid: number
  name: string
  type: string
  notnull: number
  dflt_value: string | null
  pk: number
}

export interface ForeignKeyInfo {
  id: number
  seq: number
  table: string
  from: string
  to: string
  on_update: string
  on_delete: string
  match: string
}

export interface IndexInfo {
  seq: number
  name: string
  unique: number
  origin: string
  partial: number
  columns?: { cid: number; name: string | null }[]
}

export interface SchemaObject {
  type: string
  name: string
  table_name?: string
  sql: string
}

export interface TableSchema {
  type: 'table' | 'view'
  name: string
  sql: string
  columns: ColumnInfo[]
  foreign_keys: ForeignKeyInfo[]
  indexes: IndexInfo[]
  row_count: number | null
}

export interface SchemaResponse {
  tables: TableSchema[]
  objects: SchemaObject[]
  truncated: boolean
}

export interface QueryRow {
  [key: string]: unknown
}

export interface QueryResult {
  columns: string[]
  column_types?: string[]
  rows: QueryRow[]
  row_count: number
  truncated: boolean
  changes: number
  duration_ms: number
  statement_type: 'query' | 'change' | 'explain'
  sql: string
  database?: { id: string; name: string; kind: string }
}

export interface ExplainSummary {
  scan_count: number
  search_count: number
  sort_or_temp_btree_count: number
  uses_index: boolean
  summary: string
  notes: string[]
  keyword_flags: Record<string, boolean>
}

export interface ExplainResult extends QueryResult {
  summary: ExplainSummary
}

export interface QueryTab {
  id: string
  name: string
  sql: string
  savedQueryId?: string
  folder?: string
  dirty: boolean
}

export interface SavedQuery {
  id: string
  name: string
  sql: string
  database_id: string | null
  folder: string
  created_at: string
  updated_at: string
}

export interface HistoryItem {
  id: number
  database_id: string | null
  database_name: string
  sql: string
  status: string
  duration_ms: number
  row_count: number
  message: string
  created_at: string
}

export interface ExerciseProgress {
  exercise_id?: string
  status: 'not_started' | 'in_progress' | 'completed'
  attempts: number
  completed_at?: string | null
  updated_at?: string
}

export interface Exercise {
  id: string
  title: string
  category: string
  difficulty: string
  sample_key: string
  instructions: string
  hints: string[]
  database_id?: string
  schema?: SchemaResponse
  progress?: ExerciseProgress
}

export interface ExerciseDetail extends Exercise {
  progress: ExerciseProgress
}

export interface ExerciseResult {
  passed: boolean
  message: string
  error?: unknown
  actual_columns?: string[]
  expected_columns?: string[]
  actual_preview?: QueryRow[]
  expected_preview?: QueryRow[]
  actual_row_count?: number
  expected_row_count?: number
  truncated?: boolean
}

export interface PreviewResult {
  table: string
  columns: string[]
  column_types?: string[]
  rows: QueryRow[]
  row_count: number
  truncated: boolean
}

export interface IntegrityResult {
  ok: boolean
  messages: string[]
}
