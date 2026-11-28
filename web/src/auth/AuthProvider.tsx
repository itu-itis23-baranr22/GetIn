import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { AuthContext, type AuthContextValue, type AuthStatus } from '@/auth/auth-context'
import { setUnauthorizedHandler } from '@/lib/api'
import * as authApi from '@/lib/auth-api'
import type { CurrentUser, LoginInput, RegisterInput } from '@/lib/auth-api'
import { clearSession, loadSession, saveSession } from '@/lib/auth-storage'

interface AuthState {
  status: AuthStatus
  user: CurrentUser | null
}

const ANONYMOUS: AuthState = { status: 'anonymous', user: null }

/**
 * Oturum durumunu tutar. Sayfa açılırken kayıtlı bir token varsa `GET /users/me` ile
 * doğrulanır; token geçersizse (401) oturum temizlenir ve kullanıcı çıkış yapmış sayılır.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>(() =>
    loadSession() ? { status: 'loading', user: null } : ANONYMOUS,
  )

  useEffect(() => {
    // Oturum açıkken herhangi bir istek 401 alırsa kullanıcı çıkış yapmış olur.
    setUnauthorizedHandler(() => {
      clearSession()
      setState(ANONYMOUS)
    })
    return () => setUnauthorizedHandler(null)
  }, [])

  useEffect(() => {
    if (!loadSession()) return
    let active = true
    authApi
      .getMe()
      .then((user) => {
        if (active) setState({ status: 'authenticated', user })
      })
      .catch(() => {
        // 401'de token zaten temizlendi. Ağ hatasında token saklı kalır, yenileyince tekrar denenir.
        if (active) setState(ANONYMOUS)
      })
    return () => {
      active = false
    }
  }, [])

  const startSession = useCallback((response: authApi.TokenResponse) => {
    saveSession({ token: response.accessToken, expiresAt: response.expiresAt })
    setState({ status: 'authenticated', user: response.user })
  }, [])

  const signIn = useCallback(
    async (input: LoginInput) => startSession(await authApi.login(input)),
    [startSession],
  )

  const signUp = useCallback(
    async (input: RegisterInput) => startSession(await authApi.register(input)),
    [startSession],
  )

  const signOut = useCallback(async () => {
    try {
      await authApi.logout()
    } catch {
      // Sunucuya ulaşılamasa da bu cihazdaki oturum kapatılır.
    }
    clearSession()
    setState(ANONYMOUS)
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({ ...state, signIn, signUp, signOut }),
    [state, signIn, signUp, signOut],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
