import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { AuthContext, type AuthContextValue, type AuthStatus } from '@/auth/auth-context'
import { setUnauthorizedHandler } from '@/lib/api'
import * as authApi from '@/lib/auth-api'
import type { CurrentUser, LoginInput, RegisterInput } from '@/lib/auth-api'
import { clearSession, loadSession, saveSession, sessionGeneration } from '@/lib/auth-storage'

interface AuthState {
  status: AuthStatus
  user: CurrentUser | null
}

const ANONYMOUS: AuthState = { status: 'anonymous', user: null }

/** setTimeout'un alabileceği en büyük gecikme (≈24,8 gün); daha uzun süreli token için zamanlayıcı kurulmaz. */
const MAX_TIMER_DELAY = 2 ** 31 - 1

/**
 * Oturum durumunu tutar. Sayfa açılırken kayıtlı bir token varsa `GET /users/me` ile
 * doğrulanır; token geçersizse (401) oturum temizlenir ve kullanıcı çıkış yapmış sayılır.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>(() =>
    loadSession() ? { status: 'loading', user: null } : ANONYMOUS,
  )
  // Güncel durum: işleyiciler (aşağıda) render'dan bağımsız olarak çağrıldığı için eski
  // bir state'i yakalamasınlar diye her güncelleme `commit` ile buraya da yazılır.
  const stateRef = useRef(state)
  // Her durum değişikliğinde artar: başlangıçta atılan `GET /users/me` isteği, yanıtı geldiğinde
  // bu arada durum değiştiyse (ör. doğrulama sonrası yenilenen profil) eski veriyi yazmasın.
  const versionRef = useRef(0)

  const commit = useCallback((next: AuthState) => {
    versionRef.current += 1
    stateRef.current = next
    setState(next)
  }, [])

  useEffect(() => {
    // 401 ya da 403 ACCOUNT_SUSPENDED geldiğinde karar oturum durumuna göre verilir: oturum
    // açıkken (ya da doğrulanırken) kullanıcı çıkış yapmış olur; oturum yokken gelenler
    // (ör. giriş formundaki yanlış şifre) durumu değiştirmez. İstekte token olup olmaması
    // önemli değil, çünkü süresi sayfa açıkken dolan token isteğe hiç eklenmez.
    setUnauthorizedHandler((requestGeneration) => {
      // İstek başka bir oturumdayken atılmışsa (o arada çıkış/giriş yapıldı) bu oturumu ilgilendirmez.
      if (requestGeneration !== sessionGeneration()) return
      if (stateRef.current.status === 'anonymous') return
      clearSession()
      commit(ANONYMOUS)
    })
    return () => setUnauthorizedHandler(null)
  }, [commit])

  // NFR-03: oturum, token'ın süresi dolduğu anda bir istek beklemeden kapanır.
  useEffect(() => {
    if (state.status !== 'authenticated') return
    const session = loadSession()
    const delay = session ? Math.max(0, Date.parse(session.expiresAt) - Date.now()) : 0
    if (delay > MAX_TIMER_DELAY) return
    const timer = setTimeout(() => {
      clearSession()
      commit(ANONYMOUS)
    }, delay)
    return () => clearTimeout(timer)
  }, [state.status, commit])

  useEffect(() => {
    if (!loadSession()) return
    let active = true
    const startedAt = versionRef.current
    // Yanıt geldiğinde durum bu arada değiştiyse (giriş, çıkış, güncel profil) yanıt eskidir.
    const isCurrent = () => active && versionRef.current === startedAt
    authApi
      .getMe()
      .then((user) => {
        if (isCurrent()) commit({ status: 'authenticated', user })
      })
      .catch(() => {
        // 401'de token zaten temizlendi. Ağ hatasında token saklı kalır, yenileyince tekrar denenir.
        if (isCurrent()) commit(ANONYMOUS)
      })
    return () => {
      active = false
    }
  }, [commit])

  const startSession = useCallback(
    (response: authApi.TokenResponse) => {
      saveSession({ token: response.accessToken, expiresAt: response.expiresAt })
      commit({ status: 'authenticated', user: response.user })
    },
    [commit],
  )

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
    commit(ANONYMOUS)
  }, [commit])

  const discardSession = useCallback(() => {
    clearSession()
    commit(ANONYMOUS)
  }, [commit])

  const updateUser = useCallback(
    (next: authApi.CurrentUser | ((current: authApi.CurrentUser) => authApi.CurrentUser)) => {
      const current = stateRef.current
      // Oturum bu arada kapandıysa (ör. 401) eski yanıt kullanıcıyı geri getirmesin.
      if (current.status === 'anonymous') return
      if (typeof next === 'function') {
        // Birleştirilecek bir kullanıcı yoksa (oturum hâlâ doğrulanıyor) yapılacak bir şey yok.
        if (current.user) commit({ status: 'authenticated', user: next(current.user) })
        return
      }
      // Başka hesabın geç gelen yanıtı, şimdiki hesabın profilini ezmesin.
      if (current.user && current.user.id !== next.id) return
      commit({ status: 'authenticated', user: next })
    },
    [commit],
  )

  const value = useMemo<AuthContextValue>(
    () => ({ ...state, signIn, signUp, signOut, updateUser, discardSession }),
    [state, signIn, signUp, signOut, updateUser, discardSession],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
