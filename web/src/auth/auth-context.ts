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
  /** Bu cihazdaki oturumu sunucuya istek atmadan kapatır (ör. şifre sıfırlanınca sunucu zaten kapattı). */
  discardSession: () => void
  /**
   * Sunucudan dönen güncel kullanıcıyı (ör. `PATCH /users/me` yanıtı) oturuma yazar. Fonksiyon
   * verilirse o anki kullanıcıya uygulanır (geç dönen bir yanıtı güncel veriyle birleştirmek için).
   * Oturum kapandıysa ya da bu arada başka bir hesapla giriş yapıldıysa (kimlik farklıysa) yok sayılır.
   */
  updateUser: (next: CurrentUser | ((current: CurrentUser) => CurrentUser)) => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)
