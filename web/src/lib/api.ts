import { loadSession, sessionGeneration } from '@/lib/auth-storage'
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

/** İşleve, 401'i alan isteğin başladığı andaki oturum kimliği (`sessionGeneration`) verilir. */
type UnauthorizedHandler = (requestGeneration: number) => void

let unauthorizedHandler: UnauthorizedHandler | null = null

function isSuspended(status: number, body: unknown): boolean {
  return (
    status === 403 &&
    typeof body === 'object' &&
    body !== null &&
    (body as { code?: unknown }).code === 'ACCOUNT_SUSPENDED'
  )
}

/**
 * Backend yetkisiz (401) ya da askıya alınmış hesap (403 ACCOUNT_SUSPENDED) yanıtı döndüğünde
 * çağrılacak işlevi kaydeder. İşlev, isteğin token taşıyıp taşımadığına bakılmadan çağrılır:
 * token'ın süresi sayfa açıkken dolmuşsa istek zaten token'sız gider. Oturum gerçekten açık
 * mı karar vermek (ör. giriş formundaki yanlış şifre oturumu etkilemez) AuthProvider'ın işidir.
 * İşleve isteğin başladığı andaki oturum kimliği de verilir; yanıt geç dönerse, o arada başka bir
 * oturum açılmışsa yok sayılabilsin diye.
 */
export function setUnauthorizedHandler(handler: UnauthorizedHandler | null) {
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
  // loadSession süresi dolmuş kaydı silebilir; kimlik bundan sonra alınır ki istekle tutarlı olsun.
  const requestGeneration = sessionGeneration()
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`)
  }
  // FormData (dosya yükleme, #167) için Content-Type'ı tarayıcı sınır değeriyle birlikte koyar.
  if (init.body !== undefined && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(`${API_URL}${path}`, { ...init, headers })

  const text = await response.text()
  const data: unknown = text ? JSON.parse(text) : undefined

  if (!response.ok) {
    if (response.status === 401 || isSuspended(response.status, data)) unauthorizedHandler?.(requestGeneration)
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
