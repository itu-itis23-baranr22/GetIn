/** Oturum bilgisinin tarayıcıda saklandığı localStorage anahtarı. */
export const SESSION_STORAGE_KEY = 'getin-auth'

export interface StoredSession {
  token: string
  /** ISO 8601 biçiminde, token'ın geçerlilik bitişi. */
  expiresAt: string
}

/**
 * Oturumun bellekteki kopyası. localStorage kapalıysa (gizli sekme, çerez/depolama engeli)
 * oturum sayfa açık kaldığı sürece yine de çalışsın diye token önce buradan okunur.
 */
let memorySession: StoredSession | null = null

/**
 * Oturum kimliği: her giriş (saveSession) ve her çıkış/silme (clearSession) değeri artırır. Bir istek
 * başlarken bu değeri alır; yanıt geç dönerse hangi oturuma ait olduğu bununla anlaşılır
 * (ör. A hesabının geç gelen 401'i, o arada giriş yapan B hesabının oturumunu kapatmasın).
 */
let generation = 0

export function sessionGeneration(): number {
  return generation
}

function isExpired(session: StoredSession): boolean {
  return !(Date.parse(session.expiresAt) > Date.now())
}

function readStored(): StoredSession | null {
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
      typeof parsed.expiresAt === 'string'
    ) {
      return { token: parsed.token, expiresAt: parsed.expiresAt }
    }
    removeStored() // Beklenen biçimde değil: kalıntıyı temizle.
  } catch {
    // Depolama kapalıysa ya da kayıt bozuksa kayıtlı oturum yokmuş gibi davranılır.
    removeStored()
  }
  return null
}

/**
 * Geçerli oturumu döner: önce bellekteki, yoksa localStorage'daki kayıt. Yoksa, bozuksa ya da
 * süresi dolmuşsa null döner ve kalıntıyı iki yerden de siler.
 */
export function loadSession(): StoredSession | null {
  const session = memorySession ?? readStored()
  if (!session) return null
  if (isExpired(session)) {
    clearSession()
    return null
  }
  return session
}

/** Oturumu hem belleğe hem (mümkünse) localStorage'a yazar. */
export function saveSession(session: StoredSession) {
  generation += 1
  memorySession = session
  try {
    localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(session))
  } catch {
    // Depolama kapalıysa oturum yalnızca sayfa açıkken (bellekte) geçerli olur.
  }
}

/** Oturumu hem bellekten hem localStorage'dan siler. */
export function clearSession() {
  generation += 1
  memorySession = null
  removeStored()
}

function removeStored() {
  try {
    localStorage.removeItem(SESSION_STORAGE_KEY)
  } catch {
    // Silinecek bir şey yok.
  }
}
