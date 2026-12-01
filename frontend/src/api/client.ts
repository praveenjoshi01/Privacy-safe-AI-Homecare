// The single place the interface talks to the backend.
// Endpoints and shapes are described in docs/CONTRACT.md section 6.

const BASE = '/api'
export const REQUEST_TIMEOUT_MS = 10 * 60 * 1000

export type Availability = { name: string; available: boolean }

export type Health = {
  status: string
  adapters: {
    speech: Availability
    language_models: Availability[]
    default_language_model: string
    records: string
    findings: string
    audit: string
  }
}

export type Role = 'nurse' | 'reviewer' | 'admin'
export type User = { id: string; name: string; role: Role; language: string }
export type Client = { id: string; given_name: string; family_name: string; birth_date: string }
export type Visit = {
  id: string
  client_id: string
  nurse_id: string
  started_at: string
  ended_at: string | null
}
export type EntryStatus = 'draft' | 'approved' | 'discarded'
export type EntryRef = { id: string; status: EntryStatus; author_id: string }
export type VisitItem = { visit: Visit; client: Client; entries: EntryRef[] }

export type Finding = {
  id: string
  type: 'sensor' | 'wound'
  client_id: string
  period: { start: string; end: string }
  payload: Record<string, unknown>
  confidence: 'low' | 'medium' | 'high'
  review: { status: 'unreviewed' | 'reviewed'; by: string | null; on: string | null }
  origin: { system: string; record_id: string }
}
export type CareTask = { id: string; client_id: string; description: string; status: string }

export type SourceRef = { kind: 'dictation' | 'finding' | 'entry' | 'task' | 'nurse'; id: string }
export type Sentence = {
  section: string
  text: string
  sources: SourceRef[]
  preliminary: boolean
}
export type Entry = {
  id: string
  visit_id: string
  client_id: string
  author_id: string
  status: EntryStatus
  sentences: Sentence[]
  created_at: string
  language: string
  dictation_id: string | null
  transcript: string
  transcript_language: string
  back_translation: string[]
  back_translation_language: string | null
  model: string
  approved_by: string | null
  approved_at: string | null
}
export type Context = {
  client: Client
  visit: Visit
  dictation: unknown
  recent_entries: Entry[]
  open_tasks: CareTask[]
  findings: Finding[]
}
export type SourceView = { kind: SourceRef['kind']; id: string; label: string; text: string }
export type Rejected = { text: string; section: string; reason: string }
export type EntryView = {
  entry: Entry
  client: Client
  sources: SourceView[]
  rejected: Rejected[]
}
export type Handover = {
  id: string
  client_id: string
  created_at: string
  entry_ids: string[]
  changes: string[]
  open_items: string[]
  watch_items: string[]
  acknowledged_by: string | null
  acknowledged_at: string | null
}
export type AuditRecord = { who: string; action: string; what: string; when: string }
export type ModelList = { models: Availability[]; default: string }
export type Language = { code: string; name: string }

export class ApiError extends Error {
  status: number
  kind: string
  detail: string

  constructor(status: number, kind: string, message: string) {
    super(message)
    this.status = status
    this.kind = kind
    this.detail = message
  }
}

let token: string | null = null
let onUnauthorized: (() => void) | null = null

export function setToken(value: string | null) {
  token = value
}

/** Called when a request with a token is refused with 401 (expired or ended session). */
export function setUnauthorizedHandler(handler: (() => void) | null) {
  onUnauthorized = handler
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (init.body && !(init.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }
  let reply: Response
  try {
    // A real draft takes one to two minutes on the local models, so the limit is generous.
    reply = await fetch(BASE + path, {
      ...init,
      headers,
      signal: init.signal ?? AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    })
  } catch (e) {
    if ((e as Error).name === 'TimeoutError')
      throw new ApiError(0, 'Timeout', 'The server took too long to answer.')
    throw new ApiError(0, 'Network', 'The server cannot be reached.')
  }
  if (!reply.ok) {
    const body = await reply.json().catch(() => ({}))
    if (reply.status === 401 && token && path !== '/auth/login') onUnauthorized?.()
    throw new ApiError(
      reply.status,
      typeof body.error === 'string' ? body.error : 'Error',
      typeof body.detail === 'string' ? body.detail : reply.statusText,
    )
  }
  return reply.json() as Promise<T>
}

const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) })

export const getHealth = () => request<Health>('/health')
export const login = (username: string, password: string) =>
  post<{ token: string; user: User }>('/auth/login', { username, password })
export const logout = () => post<object>('/auth/logout')
export const getMe = () => request<User>('/me')
export const getModels = () => request<ModelList>('/models')
export const getLanguages = () => request<{ languages: Language[] }>('/languages')
export const getTemplate = () => request<{ sections: string[] }>('/template')
export const getVisits = () => request<VisitItem[]>('/visits')
export const getContext = (visitId: string) => request<Context>(`/visits/${visitId}/context`)
export const listEntries = (visitId: string) =>
  request<Entry[]>(`/entries?visit_id=${encodeURIComponent(visitId)}`)
export const dictateText = (visitId: string, text: string, language: string, model?: string) =>
  post<EntryView>(`/visits/${visitId}/dictation`, { text, language, model })
export const dictateAudio = (visitId: string, audio: Blob, language: string, model?: string) => {
  const form = new FormData()
  form.append('audio', audio, 'dictation')
  form.append('language', language)
  if (model) form.append('model', model)
  return request<EntryView>(`/visits/${visitId}/dictation/audio`, { method: 'POST', body: form })
}
export const getEntry = (id: string) => request<EntryView>(`/entries/${id}`)
export const editEntry = (id: string, sentences: { section: string; text: string }[]) =>
  request<EntryView>(`/entries/${id}`, { method: 'PATCH', body: JSON.stringify({ sentences }) })
export const approveEntry = (id: string) => post<EntryView>(`/entries/${id}/approve`)
export const discardEntry = (id: string) => post<EntryView>(`/entries/${id}/discard`)
export const getHandover = (clientId: string) => request<Handover>(`/clients/${clientId}/handover`)
export const acknowledgeHandover = (id: string) => post<Handover>(`/handovers/${id}/acknowledge`)
export const getAudit = () => request<AuditRecord[]>('/audit')
export type UserName = { id: string; name: string; role: Role }
export const getUser = (id: string) => request<UserName>(`/users/${encodeURIComponent(id)}`)
