import { apiFetch } from '@/lib/api'
import { API_PREFIX } from '@/lib/env'
import type { UserSummary } from '@/lib/listings-api'

/**
 * Yoklama, puanlama, no-show itirazı ve engelleme uçları (backend: app/api/routers/ratings.py,
 * app/api/routers/users.py, app/schemas/rating.py; #49, #47).
 */

export type AttendanceStatus = 'attended' | 'no_show' | 'unmarked'

export interface Attendance {
  /** Yoklamanın kesinleştiği an: etkinliğin bitişinden 24 saat sonra (FR-33.2, FR-33.3). */
  windowClosesAt: string
  finalized: boolean
  entries: { user: UserSummary; status: AttendanceStatus }[]
}

export interface RatingTasks {
  windowOpen: boolean
  windowClosesAt: string | null
  attendees: { user: UserSummary; ratedByMe: boolean }[]
}

export interface Rating {
  id: string
  rateeId: string
  stars: number
  createdAt: string
}

export interface Dispute {
  id: string
  listingId: string
  status: 'pending' | 'accepted' | 'rejected'
  createdAt: string
}

export interface UserSummaryPage {
  page: number
  pageSize: number
  totalItems: number
  items: UserSummary[]
}

export const DISPUTE_MIN = 10
export const DISPUTE_MAX = 500

const id = encodeURIComponent
const listingPath = (listingId: string) => `${API_PREFIX}/listings/${id(listingId)}`

/** Yalnızca organizatör (US-39). */
export function getAttendance(listingId: string): Promise<Attendance> {
  return apiFetch<Attendance>(`${listingPath(listingId)}/attendance`)
}

/** Yalnızca organizatör, bitişten sonraki 24 saat içinde (US-39). */
export function markAttendance(
  listingId: string,
  entries: { userId: string; status: Exclude<AttendanceStatus, 'unmarked'> }[],
): Promise<Attendance> {
  return apiFetch<Attendance>(`${listingPath(listingId)}/attendance`, {
    method: 'PUT',
    body: JSON.stringify({ entries }),
  })
}

/** Puanlayabileceğim katılımcılar (US-24). Katılmayan ya da no-show olan 403 `NOT_AN_ATTENDEE` alır. */
export function getRatingTasks(listingId: string): Promise<RatingTasks> {
  return apiFetch<RatingTasks>(`${listingPath(listingId)}/ratings/mine`)
}

export function rateAttendee(listingId: string, rateeId: string, stars: number): Promise<Rating> {
  return apiFetch<Rating>(`${listingPath(listingId)}/ratings`, {
    method: 'POST',
    body: JSON.stringify({ rateeId, stars }),
  })
}

/** No-show işaretlemesine itiraz (US-45); puanlama penceresi kapanana kadar bir kez. */
export function disputeNoShow(listingId: string, explanation: string): Promise<Dispute> {
  return apiFetch<Dispute>(`${listingPath(listingId)}/no-show-dispute`, {
    method: 'POST',
    body: JSON.stringify({ explanation }),
  })
}

/** Engelleme (US-40); iki uç da idempotent. */
export function blockUser(userId: string): Promise<void> {
  return apiFetch<void>(`${API_PREFIX}/users/${id(userId)}/block`, { method: 'PUT' })
}

export function unblockUser(userId: string): Promise<void> {
  return apiFetch<void>(`${API_PREFIX}/users/${id(userId)}/block`, { method: 'DELETE' })
}

/** Engellediğim kullanıcılar, en son engellenen önce. */
export function getMyBlocks(page = 1, pageSize = 50): Promise<UserSummaryPage> {
  return apiFetch<UserSummaryPage>(
    `${API_PREFIX}/users/me/blocks?page=${page}&pageSize=${pageSize}`,
  )
}
