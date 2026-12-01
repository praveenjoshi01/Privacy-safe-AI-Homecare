// The single place the interface talks to the backend.
// Endpoints and shapes are described in docs/CONTRACT.md.

const BASE = '/api'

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

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

let token: string | null = null

export function setToken(value: string | null) {
  token = value
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (init.body && !(init.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }
  const reply = await fetch(BASE + path, { ...init, headers })
  if (!reply.ok) {
    const body = await reply.json().catch(() => ({}))
    throw new ApiError(reply.status, body.detail ?? reply.statusText)
  }
  return reply.json() as Promise<T>
}

export const getHealth = () => request<Health>('/health')
