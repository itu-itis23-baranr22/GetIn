import { apiFetch } from '@/lib/api'
import { API_PREFIX } from '@/lib/env'
import type { UserSummary } from '@/lib/listings-api'

/**
 * Yoklama, puanlama, no-show itirazı ve engelleme uçları (backend: app/api/routers/ratings.py,
 * app/api/routers/users.py; #49, #47).
 *
 * Zaman çizelgesi (E = başlangıç + süre): E'den E+24 saate kadar organizatör yoklamayı işaretler;
 * E+24 saatten E+72 saate kadar katılımcılar birbirini puanlar. No-show itirazı E+72 saate kadar.
 */

export type AttendanceStatus = 'attended' | 'no_show' | 'unmarked'

export interface Attendance {
  windowClosesAt: string
  finalized: boolean
  entries: { user: UserSummary; status: AttendanceStatus }[]
}

export interface RatingTasks {
  windowOpen: boolean
  windowClosesAt: string | null
  attendees: { user: UserSummary; ratedByMe: boolean }[]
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

const HOUR_MS = 60 * 60 * 1000

function listingPath(listingId: string): string {
  return `${API_PREFIX}/listings/${encodeURIComponent(listingId)}`
}

/** Etkinliğin bitişi (E). */
export function endsAt(listing: { startTime: string; durationMinutes: number }): Date {
  return new Date(new Date(listing.startTime).getTime() + listing.durationMinutes * 60 * 1000)
}

/** Puanlama penceresinin açıldığı an: yoklama kesinleşince (E+24 saat). */
export function ratingOpensAt(listing: { startTime: string; durationMinutes: number }): Date {
  return new Date(endsAt(listing).getTime() + 24 * HOUR_MS)
}

/** Puanlama penceresinin ve no-show itirazının kapandığı an (E+72 saat). */
export function ratingClosesAt(listing: { startTime: string; durationMinutes: number }): Date {
  return new Date(endsAt(listing).getTime() + 72 * HOUR_MS)
}

export function getAttendance(listingId: string): Promise<Attendance> {
  return apiFetch<Attendance>(`${listingPath(listingId)}/attendance`)
}

export function markAttendance(
  listingId: string,
  entries: { userId: string; status: 'attended' | 'no_show' }[],
): Promise<Attendance> {
  return apiFetch<Attendance>(`${listingPath(listingId)}/attendance`, {
    method: 'PUT',
    body: JSON.stringify({ entries }),
  })
}

export function getMyRatingTasks(listingId: string): Promise<RatingTasks> {
  return apiFetch<RatingTasks>(`${listingPath(listingId)}/ratings/mine`)
}

export function rateAttendee(listingId: string, rateeId: string, stars: number): Promise<unknown> {
  return apiFetch(`${listingPath(listingId)}/ratings`, {
    method: 'POST',
    body: JSON.stringify({ rateeId, stars }),
  })
}

export function disputeNoShow(listingId: string, explanation: string): Promise<Dispute> {
  return apiFetch<Dispute>(`${listingPath(listingId)}/no-show-dispute`, {
    method: 'POST',
    body: JSON.stringify({ explanation }),
  })
}

export function blockUser(userId: string): Promise<void> {
  return apiFetch<void>(`${API_PREFIX}/users/${encodeURIComponent(userId)}/block`, {
    method: 'PUT',
  })
}

export function unblockUser(userId: string): Promise<void> {
  return apiFetch<void>(`${API_PREFIX}/users/${encodeURIComponent(userId)}/block`, {
    method: 'DELETE',
  })
}

export function getMyBlocks(): Promise<UserSummaryPage> {
  return apiFetch<UserSummaryPage>(`${API_PREFIX}/users/me/blocks?pageSize=100`)
}
