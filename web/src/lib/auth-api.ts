import { apiFetch } from '@/lib/api'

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
  return apiFetch<TokenResponse>('/auth/register', { method: 'POST', body: JSON.stringify(input) })
}

export function login(input: LoginInput): Promise<TokenResponse> {
  return apiFetch<TokenResponse>('/auth/login', { method: 'POST', body: JSON.stringify(input) })
}

export function logout(): Promise<void> {
  return apiFetch<void>('/auth/logout', { method: 'POST' })
}

export function getMe(): Promise<CurrentUser> {
  return apiFetch<CurrentUser>('/users/me')
}
