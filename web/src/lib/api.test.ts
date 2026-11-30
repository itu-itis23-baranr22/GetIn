import { afterEach, describe, expect, it, vi } from 'vitest'
import { API_URL } from '@/lib/env'
import { ApiError, apiFetch, getHealth } from '@/lib/api'

function mockFetch(status: number, body?: unknown) {
  const fetchMock = vi.fn().mockResolvedValue(
    new Response(body === undefined ? null : JSON.stringify(body), { status }),
  )
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('apiFetch', () => {
  it('isteği API köküne gönderir ve JSON yanıtı döndürür', async () => {
    const fetchMock = mockFetch(200, { status: 'ok' })

    await expect(getHealth()).resolves.toEqual({ status: 'ok' })

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe(`${API_URL}/health`)
    expect(new Headers(init.headers).get('Accept')).toBe('application/json')
  })

  it('gövde varsa Content-Type: application/json ekler', async () => {
    const fetchMock = mockFetch(201, { id: 1 })

    await apiFetch('/items', { method: 'POST', body: JSON.stringify({ a: 1 }) })

    const [, init] = fetchMock.mock.calls[0]
    expect(new Headers(init.headers).get('Content-Type')).toBe('application/json')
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
})
