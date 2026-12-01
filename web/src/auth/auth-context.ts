import { createContext } from 'react'
import type { CurrentUser, LoginInput, RegisterInput } from '@/lib/auth-api'

/**
 * loading: kayıtlı oturum var, kullanıcı bilgisi doğrulanıyor.
 * authenticated: giriş yapılmış, `user` dolu.
 * anonymous: oturum yok.
 */
export type AuthStatus = 'loading' | 'authenticated' | 'anonymous'

export interface AuthContextValue {
  status: AuthStatus
  user: CurrentUser | null
  signIn: (input: LoginInput) => Promise<void>
  signUp: (input: RegisterInput) => Promise<void>
  signOut: () => Promise<void>
  /** Sunucudan dönen güncel kullanıcıyı (ör. `PATCH /users/me` yanıtı) oturuma yazar. */
  /** Bu cihazdaki oturumu sunucuya istek atmadan kapatır (ör. şifre sıfırlanınca sunucu zaten kapattı). */
  discardSession: () => void
  updateUser: (user: CurrentUser) => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)
