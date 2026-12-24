import { afterEach, describe, expect, it, vi } from 'vitest'
import { API_URL } from '@/lib/env'
import { ApiError, apiFetch, getHealth, setUnauthorizedHandler } from '@/lib/api'
import { clearSession, saveSession, sessionGeneration } from '@/lib/auth-storage'

function mockFetch(status: number, body?: unknown) {
  // Her çağrıda yeni Response: gövde yalnızca bir kez okunabilir.
  const fetchMock = vi.fn<typeof fetch>(async () =>
    new Response(body === undefined ? null : JSON.stringify(body), { status }),
  )
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

afterEach(() => {
  vi.unstubAllGlobals()
  setUnauthorizedHandler(null)
})

describe('apiFetch', () => {
  it('isteği API köküne gönderir ve JSON yanıtı döndürür', async () => {
    const fetchMock = mockFetch(200, { status: 'ok' })

    await expect(getHealth()).resolves.toEqual({ status: 'ok' })

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe(`${API_URL}/health`)
    expect(new Headers(init?.headers).get('Accept')).toBe('application/json')
  })

  it('gövde varsa Content-Type: application/json ekler', async () => {
    const fetchMock = mockFetch(201, { id: 1 })

    await apiFetch('/items', { method: 'POST', body: JSON.stringify({ a: 1 }) })

    const [, init] = fetchMock.mock.calls[0]
    expect(new Headers(init?.headers).get('Content-Type')).toBe('application/json')
  })

  it('FormData gövdesinde JSON Content-Type eklemez; sınırı tarayıcı koyar (#167)', async () => {
    const fetchMock = mockFetch(200, { id: 1 })
    const body = new FormData()
    body.append('file', new File(['x'], 'a.png', { type: 'image/png' }))

    await apiFetch('/users/me/photo', { method: 'PUT', body })

    const [, init] = fetchMock.mock.calls[0]
    expect(init?.body).toBe(body)
    expect(new Headers(init?.headers).has('Content-Type')).toBe(false)
    expect(new Headers(init?.headers).get('Accept')).toBe('application/json')
  })

  it('çağıranın verdiği Content-Type korunur', async () => {
    const fetchMock = mockFetch(200, {})

    await apiFetch('/items', { method: 'POST', body: 'a=1', headers: { 'Content-Type': 'text/plain' } })

    const [, init] = fetchMock.mock.calls[0]
    expect(new Headers(init?.headers).get('Content-Type')).toBe('text/plain')
  })

  it('boş yanıt gövdesinde undefined döndürür', async () => {
    mockFetch(204)

    await expect(apiFetch('/items/1', { method: 'DELETE' })).resolves.toBeUndefined()
  })

  it('2xx dışı yanıtta durum kodu ve gövdeyle ApiError fırlatır', async () => {
    mockFetch(503, { status: 'unavailable', database: 'unreachable' })

    const error = await apiFetch('/health/db').catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({
      status: 503,
      body: { status: 'unavailable', database: 'unreachable' },
    })
  })

  it('kayıtlı oturum varsa Authorization başlığı ekler, yoksa eklemez', async () => {
    const fetchMock = mockFetch(200, { status: 'ok' })

    await getHealth()
    expect(new Headers(fetchMock.mock.calls[0][1]?.headers).has('Authorization')).toBe(false)

    saveSession({ token: 'abc', expiresAt: '2999-01-01T00:00:00+03:00' })
    await getHealth()
    expect(new Headers(fetchMock.mock.calls[1][1]?.headers).get('Authorization')).toBe('Bearer abc')
  })

  it('oturum açıkken gelen 401’de unauthorized işleyicisini çağırır', async () => {
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    saveSession({ token: 'abc', expiresAt: '2999-01-01T00:00:00+03:00' })
    mockFetch(401, { code: 'UNAUTHENTICATED' })

    await expect(apiFetch('/users/me')).rejects.toBeInstanceOf(ApiError)

    expect(handler).toHaveBeenCalledTimes(1)
  })

  it('oturum açıkken gelen 403 ACCOUNT_SUSPENDED’da işleyiciyi çağırır, diğer 403’te çağırmaz', async () => {
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    saveSession({ token: 'abc', expiresAt: '2999-01-01T00:00:00+03:00' })

    mockFetch(403, { code: 'FORBIDDEN' })
    await expect(apiFetch('/moderation/queue')).rejects.toBeInstanceOf(ApiError)
    expect(handler).not.toHaveBeenCalled()

    mockFetch(403, { code: 'ACCOUNT_SUSPENDED' })
    await expect(apiFetch('/users/me')).rejects.toBeInstanceOf(ApiError)
    expect(handler).toHaveBeenCalledTimes(1)
  })

  it('süresi dolmuş token isteğe eklenmez ama 401 yine işleyiciye bildirilir', async () => {
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    saveSession({ token: 'abc', expiresAt: '2000-01-01T00:00:00+03:00' })
    const fetchMock = mockFetch(401, { code: 'UNAUTHENTICATED' })

    await expect(apiFetch('/users/me')).rejects.toBeInstanceOf(ApiError)

    expect(new Headers(fetchMock.mock.calls[0][1]?.headers).has('Authorization')).toBe(false)
    expect(handler).toHaveBeenCalledTimes(1)
  })

  it('oturum yokken gelen 401 de işleyiciye bildirilir (oturum olup olmadığına AuthProvider karar verir)', async () => {
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    mockFetch(401, { code: 'INVALID_CREDENTIALS' })

    await expect(apiFetch('/auth/login', { method: 'POST', body: '{}' })).rejects.toBeInstanceOf(
      ApiError,
    )

    expect(handler).toHaveBeenCalledTimes(1)
  })

  it('401 ve 403 ACCOUNT_SUSPENDED dışındaki hatalar işleyiciyi çağırmaz', async () => {
    const handler = vi.fn()
    setUnauthorizedHandler(handler)

    for (const [status, code] of [
      [403, 'FORBIDDEN'],
      [404, 'NOT_FOUND'],
      [422, 'VALIDATION_FAILED'],
      [429, 'TOO_MANY_LOGIN_ATTEMPTS'],
      [500, 'INTERNAL_ERROR'],
    ] as const) {
      mockFetch(status, { code })
      await expect(apiFetch('/auth/login')).rejects.toBeInstanceOf(ApiError)
    }

    expect(handler).not.toHaveBeenCalled()
  })

  it('işleyiciye isteğin başladığı andaki oturum kimliğini verir (geç dönen 401 başka oturuma ait olabilir)', async () => {
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    saveSession({ token: 'a', expiresAt: '2999-01-01T00:00:00+03:00' })
    const startedWith = sessionGeneration()
    let answer!: (response: Response) => void
    vi.stubGlobal(
      'fetch',
      vi.fn<typeof fetch>(() => new Promise<Response>((resolve) => (answer = resolve))),
    )

    const pending = apiFetch('/users/me').catch((e: unknown) => e)
    clearSession()
    saveSession({ token: 'b', expiresAt: '2999-01-01T00:00:00+03:00' })
    answer(new Response('{}', { status: 401 }))
    await pending

    expect(handler).toHaveBeenCalledWith(startedWith)
    expect(sessionGeneration()).not.toBe(startedWith)
  })
})
