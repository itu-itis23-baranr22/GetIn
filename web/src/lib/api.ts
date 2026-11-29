import { loadSession } from '@/lib/auth-storage'
import { API_URL } from '@/lib/env'

/** Backend 2xx dışı bir yanıt döndüğünde fırlatılır. */
export class ApiError extends Error {
  readonly status: number
  readonly body: unknown

  constructor(status: number, body: unknown) {
    super(`API request failed (HTTP ${status})`)
    this.name = 'ApiError'
    this.status = status
    this.body = body
  }
}

let unauthorizedHandler: (() => void) | null = null

function isSuspended(status: number, body: unknown): boolean {
  return (
    status === 403 &&
    typeof body === 'object' &&
    body !== null &&
    (body as { code?: unknown }).code === 'ACCOUNT_SUSPENDED'
  )
}

/**
 * Oturum açıkken backend oturumun bittiğini bildirdiğinde (401 ya da 403 ACCOUNT_SUSPENDED)
 * çağrılacak işlevi kaydeder. AuthProvider bunu kullanıp kullanıcıyı çıkış yaptırır.
 */
export function setUnauthorizedHandler(handler: (() => void) | null) {
  unauthorizedHandler = handler
}

/**
 * Backend'e JSON isteği atan ince sarmalayıcı.
 * `path` API köküne göre verilir: `apiFetch('/health')`.
 * Kayıtlı bir oturum varsa isteğe `Authorization: Bearer` başlığı eklenir.
 */
export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('Accept', 'application/json')
  const token = loadSession()?.token
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`)
  }
  if (init.body !== undefined && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(`${API_URL}${path}`, { ...init, headers })

  const text = await response.text()
  const data: unknown = text ? JSON.parse(text) : undefined

  if (!response.ok) {
    // Oturum açıkken gelen 401 (token geçersiz ya da süresi dolmuş) ve 403 ACCOUNT_SUSPENDED
    // (hesap askıya alınmış ya da banlanmış) "oturum bitti" demektir. Oturum yokken gelen
    // 401 yanlış şifredir, oturumu etkilemez.
    if (token && (response.status === 401 || isSuspended(response.status, data))) {
      unauthorizedHandler?.()
    }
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
