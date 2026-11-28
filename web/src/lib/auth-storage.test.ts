import { describe, expect, it } from 'vitest'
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
})
