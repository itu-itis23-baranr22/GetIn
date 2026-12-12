import { render } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { vi } from 'vitest'
import { AuthProvider } from '@/auth/AuthProvider'
import type { CurrentUser, TokenResponse } from '@/lib/auth-api'
import { saveSession } from '@/lib/auth-storage'
import { API_PREFIX, API_URL } from '@/lib/env'
import { routes } from '@/routes/routes'

export const USER: CurrentUser = {
  id: '11111111-1111-4111-8111-111111111111',
  email: 'ada@example.com',
  displayName: 'Ada Lovelace',
  photoUrl: null,
  bio: null,
  bioStatus: 'visible',
  interests: [],
  verifiedStudent: null,
  pendingStudentVerification: null,
  trust: { score: null, ratingCount: 0, isNewMember: true, oftenCancels: false },
  isModerator: false,
  memberSince: '2026-11-01T10:00:00+03:00',
}

export const TOKEN_RESPONSE: TokenResponse = {
  accessToken: 'test-token',
  tokenType: 'bearer',
  expiresAt: '2999-01-01T00:00:00+03:00',
  user: USER,
}

export function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', ...headers },
  })
}

/** Backend'in application/problem+json hata yanıtı. */
export function problem(
  status: number,
  code: string,
  detail: string,
  errors?: { field: string; code: string; message: string }[],
) {
  return jsonResponse({ title: code, status, code, detail, ...(errors && { errors }) }, status)
}

type Handler = Response | ((init: RequestInit | undefined) => Response | Promise<Response>)

/**
 * fetch'i sahte bir backend ile değiştirir. Anahtarlar `"POST /auth/login"` biçimindedir;
 * tanımsız bir istek ya da `/api/v1` önekini unutan bir istek atılırsa test hata verir.
 */
export function stubApi(handlers: Record<string, Handler>) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input)
    const fullPath = url.startsWith(API_URL) ? url.slice(API_URL.length) : url
    // Gerçek backend uçları /api/v1 altındadır; önek unutulursa istek 404 alır. Test de aynı
    // şekilde hata versin. Handler anahtarları önek olmadan yazılır: "POST /auth/login".
    if (!fullPath.startsWith(`${API_PREFIX}/`)) {
      throw new Error(`İstek ${API_PREFIX} önekini içermiyor: ${fullPath}`)
    }
    const key = `${init?.method ?? 'GET'} ${fullPath.slice(API_PREFIX.length)}`
    // Sorgu dizgisiyle tam eşleşme yoksa yolun kendisine bakılır: "GET /notifications".
    const handler = handlers[key] ?? handlers[key.split('?')[0]]
    if (!handler) throw new Error(`Beklenmeyen istek: ${key}`)
    return typeof handler === 'function' ? handler(init) : handler.clone()
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

/** Tarayıcıda kayıtlı bir oturum varmış gibi başlatır (sayfa yenilenince giriş korunur). */
export function startSignedIn() {
  saveSession({ token: 'test-token', expiresAt: TOKEN_RESPONSE.expiresAt })
}

export function renderApp(path = '/') {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <AuthProvider>
      <RouterProvider router={router} />
    </AuthProvider>,
  )
  return router
}
