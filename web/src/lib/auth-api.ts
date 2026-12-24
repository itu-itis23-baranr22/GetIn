import { apiFetch } from '@/lib/api'
import { API_PREFIX } from '@/lib/env'

export type ExperienceLevel = 'beginner' | 'intermediate' | 'advanced'

export interface Interest {
  categoryId: string
  categoryName: string
  experienceLevel: ExperienceLevel
}

/** `GET /users/me` ve giriş/kayıt yanıtındaki kullanıcı (backend: app/schemas/user.py). */
export interface CurrentUser {
  id: string
  email: string
  displayName: string
  photoUrl: string | null
  bio: string | null
  bioStatus: 'visible' | 'under_review' | 'removed'
  interests: Interest[]
  verifiedStudent: { universityId: string; universityName: string } | null
  pendingStudentVerification: { email: string; expiresAt: string } | null
  trust: {
    score: number | null
    ratingCount: number
    isNewMember: boolean
    oftenCancels: boolean
  }
  isModerator: boolean
  memberSince: string
}

export interface TokenResponse {
  accessToken: string
  tokenType: 'bearer'
  expiresAt: string
  user: CurrentUser
}

export interface RegisterInput {
  name: string
  email: string
  password: string
  isAdult: boolean
  privacyNoticeAccepted: boolean
}

export interface LoginInput {
  email: string
  password: string
}

export function register(input: RegisterInput): Promise<TokenResponse> {
  return apiFetch<TokenResponse>(`${API_PREFIX}/auth/register`, { method: 'POST', body: JSON.stringify(input) })
}

export function login(input: LoginInput): Promise<TokenResponse> {
  return apiFetch<TokenResponse>(`${API_PREFIX}/auth/login`, { method: 'POST', body: JSON.stringify(input) })
}

export function logout(): Promise<void> {
  return apiFetch<void>(`${API_PREFIX}/auth/logout`, { method: 'POST' })
}

export function getMe(): Promise<CurrentUser> {
  return apiFetch<CurrentUser>(`${API_PREFIX}/users/me`)
}

export interface PublicProfile {
  id: string
  displayName: string
  photoUrl: string | null
  bio: string | null
  interests: Interest[]
  verifiedStudent: { universityId: string; universityName: string } | null
  trust: CurrentUser['trust']
  memberSince: string
  /** Bakan kullanıcı bu kişiyi engellemiş mi (US-40, FR-38). */
  isBlockedByMe: boolean
}

export interface Category {
  id: string
  name: string
  description: string
}

/** `PATCH /users/me` gövdesi: yalnızca değişen alanlar gönderilir; `interests` listenin tamamını değiştirir. */
export interface UpdateProfileInput {
  displayName?: string
  bio?: string | null
  interests?: { categoryId: string; experienceLevel: ExperienceLevel }[]
}

export function updateMe(input: UpdateProfileInput): Promise<CurrentUser> {
  return apiFetch<CurrentUser>(`${API_PREFIX}/users/me`, { method: 'PATCH', body: JSON.stringify(input) })
}

/**
 * Profil fotoğrafını yükler ya da değiştirir (#167): JPEG veya PNG, en fazla 5 MB, alan adı "file".
 * Sunucu resmi 256x256 JPEG'e çevirir ve güncel kullanıcıyı döner. Web, PATCH ile photoUrl
 * göndermez: backend'de photoUrl gönderen PATCH yüklenmiş fotoğrafı siler.
 */
export function uploadPhoto(file: File): Promise<CurrentUser> {
  const body = new FormData()
  body.append('file', file)
  return apiFetch<CurrentUser>(`${API_PREFIX}/users/me/photo`, { method: 'PUT', body })
}

/** Profil fotoğrafını siler (#167); photoUrl null olur. */
export function deletePhoto(): Promise<void> {
  return apiFetch<void>(`${API_PREFIX}/users/me/photo`, { method: 'DELETE' })
}

/** Hesabı siler (FR-06); onay için şu anki şifre gerekir. Başarılı olunca token geçersizdir. */
export function deleteMe(password: string): Promise<void> {
  return apiFetch<void>(`${API_PREFIX}/users/me`, { method: 'DELETE', body: JSON.stringify({ password }) })
}

export function getPublicProfile(userId: string): Promise<PublicProfile> {
  return apiFetch<PublicProfile>(`${API_PREFIX}/users/${encodeURIComponent(userId)}`)
}

export async function getCategories(): Promise<Category[]> {
  const response = await apiFetch<{ items: Category[] }>(`${API_PREFIX}/categories`)
  return response.items
}

export function requestPasswordReset(email: string): Promise<void> {
  return apiFetch<void>(`${API_PREFIX}/auth/password-reset/request`, {
    method: 'POST',
    body: JSON.stringify({ email }),
  })
}

export function confirmPasswordReset(token: string, newPassword: string): Promise<void> {
  return apiFetch<void>(`${API_PREFIX}/auth/password-reset/confirm`, {
    method: 'POST',
    body: JSON.stringify({ token, newPassword }),
  })
}

export interface StudentVerificationPending {
  email: string
  expiresAt: string
}

export interface StudentVerificationResult {
  verifiedStudent: { universityId: string; universityName: string }
  verifiedAt: string
}

/** Okul adresine 24 saat geçerli doğrulama linki gönderir (US-07). */
export function requestStudentVerification(email: string): Promise<StudentVerificationPending> {
  return apiFetch<StudentVerificationPending>(`${API_PREFIX}/users/me/student-verification`, {
    method: 'POST',
    body: JSON.stringify({ email }),
  })
}

/** E-postadaki linkin token'ını onaylar; giriş gerektirmez. */
export function confirmStudentVerification(token: string): Promise<StudentVerificationResult> {
  return apiFetch<StudentVerificationResult>(`${API_PREFIX}/student-verification/confirm`, {
    method: 'POST',
    body: JSON.stringify({ token }),
  })
}
