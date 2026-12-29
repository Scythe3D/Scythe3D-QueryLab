const API_BASE = import.meta.env.BASE_URL.replace(/\/$/, '')

export class ApiError extends Error {
  status: number
  detail: unknown

  constructor(status: number, detail: unknown) {
    super(typeof detail === 'string' ? detail : 'Request failed')
    this.status = status
    this.detail = detail
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    credentials: 'include',
    ...options,
    headers: {
      ...(typeof options.body === 'string' ? { 'Content-Type': 'application/json' } : {}),
      ...(options.body instanceof Blob ? { 'Content-Type': 'application/octet-stream' } : {}),
      ...options.headers,
    },
  })
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith('/api/auth')) {
      window.dispatchEvent(new Event('ql:unauthorized'))
    }
    let detail: unknown = response.statusText
    try {
      const body = await response.json()
      detail = body.detail ?? detail
    } catch {
      // Keep the HTTP status text when the API does not return JSON.
    }
    throw new ApiError(response.status, detail)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

function post<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) })
}

export async function getMe(): Promise<import('../types/api').AuthUser> {
  return request<import('../types/api').AuthUser>('/api/auth/me')
}

export async function login(username: string, password: string): Promise<import('../types/api').AuthUser> {
  return post<import('../types/api').AuthUser>('/api/auth/login', { username, password })
}

export async function register(username: string, password: string): Promise<import('../types/api').AuthUser> {
  return post<import('../types/api').AuthUser>('/api/auth/register', { username, password })
}

export async function demoLogin(): Promise<import('../types/api').AuthUser> {
  return post<import('../types/api').AuthUser>('/api/auth/demo')
}

export async function logout(): Promise<void> {
  await request<void>('/api/auth/logout', { method: 'POST' })
}

export const api = {
  health: () => request<{ status: string; application: string }>('/api/health'),
  databases: () => request<import('../types/api').DatabaseInfo[]>('/api/databases'),
  samples: () => request<import('../types/api').SampleInfo[]>('/api/databases/samples'),
  createDatabase: (name: string) =>
    post<import('../types/api').DatabaseInfo>('/api/databases', { name }),
  importDatabase: (name: string, file: File) =>
    request<import('../types/api').DatabaseInfo>(`/api/databases/import?name=${encodeURIComponent(name)}`, { method: 'POST', body: file }),
  renameDatabase: (id: string, name: string) =>
    request<import('../types/api').DatabaseInfo>(`/api/databases/${id}`, { method: 'PATCH', body: JSON.stringify({ name }) }),
  installSample: (sampleId: string) =>
    post<import('../types/api').DatabaseInfo>(`/api/databases/samples/${sampleId}/install`),
  deleteDatabase: (id: string) => request<{ deleted: boolean }>(`/api/databases/${id}`, { method: 'DELETE' }),
  schema: (id: string) => request<import('../types/api').SchemaResponse>(`/api/databases/${id}/schema`),
  preview: (id: string, table: string, limit = 100) =>
    request<import('../types/api').PreviewResult>(`/api/databases/${id}/preview/${encodeURIComponent(table)}?limit=${limit}`),
  integrity: (id: string) => request<import('../types/api').IntegrityResult>(`/api/databases/${id}/integrity`),
  backup: (id: string) => post<{ name: string; bytes: number }>(`/api/databases/${id}/backup`),
  execute: (databaseId: string, sql: string, confirmed = false) =>
    post<import('../types/api').QueryResult>('/api/query', { database_id: databaseId, sql, confirmed }),
  explain: (databaseId: string, sql: string) =>
    post<import('../types/api').ExplainResult>('/api/query/explain', { database_id: databaseId, sql }),
  exportCsvUrl: (databaseId: string, sql: string) =>
    `${API_BASE}/api/results/export.csv?database_id=${encodeURIComponent(databaseId)}&sql=${encodeURIComponent(sql)}`,
  savedQueries: (search = '', databaseId?: string) => {
    const params = new URLSearchParams()
    if (search) params.set('search', search)
    if (databaseId) params.set('database_id', databaseId)
    const suffix = params.toString() ? `?${params.toString()}` : ''
    return request<import('../types/api').SavedQuery[]>(`/api/saved-queries${suffix}`)
  },
  saveQuery: (query: Partial<import('../types/api').SavedQuery> & { name: string; sql: string }) =>
    post<import('../types/api').SavedQuery>('/api/saved-queries', query),
  updateSavedQuery: (id: string, query: Partial<import('../types/api').SavedQuery> & { name: string; sql: string }) =>
    request<import('../types/api').SavedQuery>(`/api/saved-queries/${id}`, { method: 'PUT', body: JSON.stringify(query) }),
  deleteSavedQuery: (id: string) => request<{ deleted: boolean }>(`/api/saved-queries/${id}`, { method: 'DELETE' }),
  history: (databaseId?: string, limit = 100) => {
    const params = new URLSearchParams({ limit: String(limit) })
    if (databaseId) params.set('database_id', databaseId)
    return request<import('../types/api').HistoryItem[]>(`/api/history?${params.toString()}`)
  },
  clearHistory: (databaseId?: string) =>
    request<{ deleted: number }>(`/api/history${databaseId ? `?database_id=${encodeURIComponent(databaseId)}` : ''}`, { method: 'DELETE' }),
  exercises: () => request<import('../types/api').Exercise[]>('/api/exercises'),
  exercise: (id: string) => request<import('../types/api').ExerciseDetail>(`/api/exercises/${id}`),
  evaluateExercise: (id: string, sql: string) =>
    post<import('../types/api').ExerciseResult>(`/api/exercises/${id}/evaluate`, { sql }),
  exerciseSolution: (id: string) => request<{ exercise_id: string; solution_sql: string }>(`/api/exercises/${id}/solution`),
  resetExerciseProgress: () => request<{ reset: boolean }>('/api/exercises/progress', { method: 'DELETE' }),
}
