import { describe, expect, it, vi } from 'vitest'
import {
  clearSession,
  loadSession,
  saveSession,
  SESSION_STORAGE_KEY,
} from '@/lib/auth-storage'

describe('auth-storage', () => {
  it('kaydedilen oturumu geri okur', () => {
    saveSession({ token: 'abc', expiresAt: '2999-01-01T00:00:00+03:00' })

    expect(loadSession()).toEqual({ token: 'abc', expiresAt: '2999-01-01T00:00:00+03:00' })
  })

  it('kayıt yoksa null döner', () => {
    expect(loadSession()).toBeNull()
  })

  it('süresi dolmuş oturumu null döner ve siler', () => {
    saveSession({ token: 'abc', expiresAt: '2000-01-01T00:00:00+03:00' })

    expect(loadSession()).toBeNull()
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull()
  })

  it('bozuk kaydı yok sayar ve siler', () => {
    localStorage.setItem(SESSION_STORAGE_KEY, '{not json')
    expect(loadSession()).toBeNull()

    localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify({ token: 1 }))
    expect(loadSession()).toBeNull()
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull()
  })

  it('clearSession kaydı siler', () => {
    saveSession({ token: 'abc', expiresAt: '2999-01-01T00:00:00+03:00' })

    clearSession()

    expect(loadSession()).toBeNull()
  })

  it('localStorage yazılamıyorsa oturum bellekte tutulur', () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('Depolama kapalı', 'QuotaExceededError')
    })

    saveSession({ token: 'abc', expiresAt: '2999-01-01T00:00:00+03:00' })

    expect(localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull()
    expect(loadSession()).toEqual({ token: 'abc', expiresAt: '2999-01-01T00:00:00+03:00' })
  })

  it('localStorage okunamıyorsa hata fırlatmaz, bellekteki oturumu kullanır', () => {
    saveSession({ token: 'abc', expiresAt: '2999-01-01T00:00:00+03:00' })
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new DOMException('Depolama kapalı', 'SecurityError')
    })

    expect(loadSession()?.token).toBe('abc')
    clearSession()
    expect(loadSession()).toBeNull()
  })

  it('önce belleğe, yoksa localStorage’a bakar', () => {
    saveSession({ token: 'memory', expiresAt: '2999-01-01T00:00:00+03:00' })
    localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ token: 'stored', expiresAt: '2999-01-01T00:00:00+03:00' }),
    )
    expect(loadSession()?.token).toBe('memory')

    clearSession()
    localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ token: 'stored', expiresAt: '2999-01-01T00:00:00+03:00' }),
    )
    expect(loadSession()?.token).toBe('stored')
  })

  it('bellekteki oturumun süresi dolunca da null döner ve iki yeri de temizler', () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    const now = Date.now()
    saveSession({ token: 'abc', expiresAt: new Date(now + 60_000).toISOString() })
    expect(loadSession()?.token).toBe('abc')

    vi.setSystemTime(now + 61_000)

    expect(loadSession()).toBeNull()
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull()
  })

  it('clearSession hem belleği hem localStorage’ı temizler', () => {
    saveSession({ token: 'abc', expiresAt: '2999-01-01T00:00:00+03:00' })

    clearSession()
    localStorage.clear()

    expect(loadSession()).toBeNull()
  })
})
