/** Oturum bilgisinin tarayıcıda saklandığı localStorage anahtarı. */
export const SESSION_STORAGE_KEY = 'getin-auth'

export interface StoredSession {
  token: string
  /** ISO 8601 biçiminde, token'ın geçerlilik bitişi. */
  expiresAt: string
}

/** Kayıtlı oturumu döner; yoksa, bozuksa ya da süresi dolmuşsa null (ve kaydı siler). */
export function loadSession(): StoredSession | null {
  try {
    const raw = localStorage.getItem(SESSION_STORAGE_KEY)
    if (!raw) return null
    const parsed: unknown = JSON.parse(raw)
    if (
      typeof parsed === 'object' &&
      parsed !== null &&
      'token' in parsed &&
      'expiresAt' in parsed &&
      typeof parsed.token === 'string' &&
      typeof parsed.expiresAt === 'string' &&
      Date.parse(parsed.expiresAt) > Date.now()
    ) {
      return { token: parsed.token, expiresAt: parsed.expiresAt }
    }
    localStorage.removeItem(SESSION_STORAGE_KEY)
  } catch {
    // Depolama kapalıysa ya da kayıt bozuksa oturum yokmuş gibi davranılır.
  }
  return null
}

export function saveSession(session: StoredSession) {
  try {
    localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(session))
  } catch {
    // Depolama kapalıysa (gizli sekme vb.) oturum yalnızca sayfa açıkken geçerli olur.
  }
}

export function clearSession() {
  try {
    localStorage.removeItem(SESSION_STORAGE_KEY)
  } catch {
    // Silinecek bir şey yok.
  }
}
