import { API_URL } from '@/lib/env'

/** Backend 2xx dışı bir yanıt döndüğünde fırlatılır. */
export class ApiError extends Error {
  readonly status: number
  readonly body: unknown

  constructor(status: number, body: unknown) {
    super(`API isteği başarısız oldu (HTTP ${status})`)
    this.name = 'ApiError'
    this.status = status
    this.body = body
  }
}

/**
 * Backend'e JSON isteği atan ince sarmalayıcı.
 * `path` API köküne göre verilir: `apiFetch('/health')`.
 */
export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('Accept', 'application/json')
  if (init.body !== undefined && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(`${API_URL}${path}`, { ...init, headers })

  const text = await response.text()
  const data: unknown = text ? JSON.parse(text) : undefined

  if (!response.ok) {
    throw new ApiError(response.status, data)
  }
  return data as T
}

/** `GET /health` yanıtı (backend: app/schemas/health.py). */
export interface HealthResponse {
  status: string
}

export function getHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>('/health')
}
