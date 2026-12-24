import { apiFetch } from '@/lib/api'
import { API_PREFIX } from '@/lib/env'
import type { ListingStatus, UserSummary } from '@/lib/listings-api'

/** Katılım uçları (backend: app/api/routers/participation.py, app/schemas/participation.py; #34). */

export type JoinRequestStatus =
  | 'pending'
  | 'approved'
  | 'waitlisted'
  | 'offered'
  | 'rejected'
  | 'expired'
  | 'withdrawn'
  | 'removed'

/** Kullanıcının hâlâ ilgilendiği istekler; aynı ilana yeni istek gönderilemez (US-18-S2). */
export const ACTIVE_STATUSES: readonly JoinRequestStatus[] = ['pending', 'approved', 'waitlisted', 'offered']

export const MESSAGE_MAX = 300

export interface JoinRequest {
  id: string
  listing: { id: string; title: string; startTime: string; status: ListingStatus }
  applicant: UserSummary
  message: string | null
  status: JoinRequestStatus
  /** Yalnızca bekleme listesindeyken: 1 = sıradaki. */
  waitlistPosition: number | null
  /** Yalnızca `offered` durumunda: yer teklifinin son geçerlilik zamanı (US-20). */
  offer: { offeredAt: string; expiresAt: string } | null
  promotedFromWaitlist: boolean
  /** Yalnızca otomatik moderasyon çıkarmasında dolu; organizatör çıkarmasında null. */
  removalReason?: string | null
  createdAt: string
  updatedAt: string
}

export interface JoinRequestPage {
  page: number
  pageSize: number
  totalItems: number
  items: JoinRequest[]
}

export interface WithdrawResponse {
  joinRequest: JoinRequest
  lastMinuteCancellation: boolean
}

export interface Participant {
  user: UserSummary
  joinRequestId: string
  approvedAt: string
  promotedFromWaitlist: boolean
}

export interface ParticipantList {
  organizer: UserSummary
  items: Participant[]
}

const id = encodeURIComponent

function query(params: Record<string, string | number | boolean | string[] | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined) continue
    for (const item of Array.isArray(value) ? value : [value]) search.append(key, String(item))
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

/** Sonuç: onay gerekiyorsa `pending`, açık ilanda `approved`, doluysa `waitlisted` (US-18, US-36). */
export function sendJoinRequest(listingId: string, message: string | null): Promise<JoinRequest> {
  return apiFetch<JoinRequest>(`${API_PREFIX}/listings/${id(listingId)}/join-requests`, {
    method: 'POST',
    body: JSON.stringify({ message }),
  })
}

/** Yalnızca organizatör; alınma sırasına (bekleme listesi sırası) göre. */
export function getListingJoinRequests(
  listingId: string,
  options: { statuses?: JoinRequestStatus[]; page?: number; pageSize?: number } = {},
): Promise<JoinRequestPage> {
  return apiFetch<JoinRequestPage>(
    `${API_PREFIX}/listings/${id(listingId)}/join-requests${query({
      status: options.statuses,
      page: options.page,
      pageSize: options.pageSize,
    })}`,
  )
}

/** Yalnızca organizatör ve onaylı katılımcılar. */
export function getParticipants(listingId: string): Promise<ParticipantList> {
  return apiFetch<ParticipantList>(`${API_PREFIX}/listings/${id(listingId)}/participants`)
}

/** İsteklerim ve katılımlarım; ilan başlangıcına göre, en yakını önce. */
export function getMyJoinRequests(
  options: {
    statuses?: JoinRequestStatus[]
    upcomingOnly?: boolean
    page?: number
    pageSize?: number
  } = {},
): Promise<JoinRequestPage> {
  return apiFetch<JoinRequestPage>(
    `${API_PREFIX}/users/me/join-requests${query({
      status: options.statuses,
      upcomingOnly: options.upcomingOnly,
      page: options.page,
      pageSize: options.pageSize,
    })}`,
  )
}

function action<T>(requestId: string, path: string, body?: unknown): Promise<T> {
  return apiFetch<T>(`${API_PREFIX}/join-requests/${id(requestId)}/${path}`, {
    method: 'POST',
    ...(body !== undefined && { body: JSON.stringify(body) }),
  })
}

export const approveJoinRequest = (requestId: string) => action<JoinRequest>(requestId, 'approve')

export const rejectJoinRequest = (requestId: string, reason: string | null = null) =>
  action<JoinRequest>(requestId, 'reject', { reason })

export const removeParticipant = (requestId: string, reason: string | null = null) =>
  action<JoinRequest>(requestId, 'remove', { reason })

/** İsteği geri çekme ya da etkinlikten ayrılma (US-21). */
export const withdrawJoinRequest = (requestId: string) =>
  action<WithdrawResponse>(requestId, 'withdraw')

export const acceptOffer = (requestId: string) => action<JoinRequest>(requestId, 'offer/accept')

export const declineOffer = (requestId: string) => action<JoinRequest>(requestId, 'offer/decline')
