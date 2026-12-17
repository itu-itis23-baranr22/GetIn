import { apiFetch } from '@/lib/api'
import { API_PREFIX } from '@/lib/env'

// Kulüp istemcisi (US-13, US-14, US-15, US-34; FR-14 – FR-17). Backend: app/api/routers/clubs.py.

export const CLUB_NAME_MIN = 3
export const CLUB_NAME_MAX = 100
export const CLUB_DESCRIPTION_MIN = 10
export const CLUB_DESCRIPTION_MAX = 2000
export const MEMBERSHIP_MESSAGE_MAX = 300

export interface Page<T> {
  page: number
  pageSize: number
  totalItems: number
  items: T[]
}

export interface UserRef {
  id: string
  displayName: string
  photoUrl?: string | null
}

export type ClubRole = 'admin' | 'member'
export type RequestStatus = 'pending' | 'accepted' | 'rejected'

export interface Club {
  id: string
  name: string
  university: { id: string; name: string }
  description: string
  logoUrl: string | null
  memberCount: number
  status: 'pending' | 'active' | 'rejected'
  createdAt: string
  /** Bakan kullanıcının ilişkisi; ziyaretçide `role: none`. */
  viewer: { role: ClubRole | 'none'; membershipRequestStatus: RequestStatus | null }
}

export interface ClubMember {
  user: UserRef
  role: ClubRole
  joinedAt: string
}

export interface MembershipRequest {
  id: string
  clubId: string
  user: UserRef
  message: string | null
  status: RequestStatus
  createdAt: string
  decidedAt: string | null
}

/** `GET /listings?clubId=` öğesinin kulüp sayfasında kullanılan kısmı (sözleşme: ListingSummary). */
export interface ClubEvent {
  id: string
  title: string
  startTime: string
  publicArea: { district: string; city: string }
  placesLeft: number
  waitlistOnly: boolean
  audience: 'everyone' | 'verified_students' | 'one_university' | 'club_members'
  status: string
}

const clubPath = (clubId: string) => `${API_PREFIX}/clubs/${encodeURIComponent(clubId)}`

export function listClubs(q: string, page: number, pageSize = 20): Promise<Page<Club>> {
  const query = new URLSearchParams({ page: String(page), pageSize: String(pageSize) })
  if (q.trim()) query.set('q', q.trim())
  return apiFetch(`${API_PREFIX}/clubs?${query}`)
}

export function getClub(clubId: string): Promise<Club> {
  return apiFetch(clubPath(clubId))
}

/**
 * Üyesi ya da yöneticisi olduğum aktif kulüpler, ada göre (`GET /users/me/clubs`, #32).
 * `role: 'admin'` resmi etkinlik açabileceğim kulüpleri verir (FR-16).
 */
export function getMyClubs(role: ClubRole | null, page = 1, pageSize = 100): Promise<Page<Club>> {
  const query = new URLSearchParams({ page: String(page), pageSize: String(pageSize) })
  if (role) query.set('role', role)
  return apiFetch(`${API_PREFIX}/users/me/clubs?${query}`)
}

export function requestClub(input: { name: string; universityId: string; description: string }): Promise<Club> {
  return apiFetch(`${API_PREFIX}/clubs`, { method: 'POST', body: JSON.stringify(input) })
}

/** Kulübün yaklaşan resmi etkinlikleri (FR-17.1), başlangıç saatine göre. */
export function getClubEvents(clubId: string, page = 1, pageSize = 20): Promise<Page<ClubEvent>> {
  const query = new URLSearchParams({ clubId, page: String(page), pageSize: String(pageSize) })
  return apiFetch(`${API_PREFIX}/listings?${query}`)
}

export function requestMembership(clubId: string, message: string | null): Promise<MembershipRequest> {
  return apiFetch(`${clubPath(clubId)}/membership-requests`, {
    method: 'POST',
    body: JSON.stringify({ message }),
  })
}

export function getMembershipRequests(clubId: string, page = 1): Promise<Page<MembershipRequest>> {
  return apiFetch(`${clubPath(clubId)}/membership-requests?status=pending&page=${page}&pageSize=20`)
}

export function decideMembership(
  clubId: string,
  requestId: string,
  decision: 'accept' | 'reject',
): Promise<MembershipRequest> {
  return apiFetch(`${clubPath(clubId)}/membership-requests/${encodeURIComponent(requestId)}/${decision}`, {
    method: 'POST',
  })
}

export function getMembers(clubId: string, page = 1): Promise<Page<ClubMember>> {
  return apiFetch(`${clubPath(clubId)}/members?page=${page}&pageSize=20`)
}

export function setMemberRole(clubId: string, userId: string, role: ClubRole): Promise<ClubMember> {
  return apiFetch(`${clubPath(clubId)}/members/${encodeURIComponent(userId)}`, {
    method: 'PATCH',
    body: JSON.stringify({ role }),
  })
}

export function removeMember(clubId: string, userId: string): Promise<void> {
  return apiFetch(`${clubPath(clubId)}/members/${encodeURIComponent(userId)}`, { method: 'DELETE' })
}

export function leaveClub(clubId: string): Promise<void> {
  return apiFetch(`${clubPath(clubId)}/members/me`, { method: 'DELETE' })
}

/** "Sat 12 Dec, 09:00" (İstanbul saati). */
export function formatEventTime(iso: string): string {
  return new Date(iso).toLocaleString('en-GB', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'Europe/Istanbul',
  })
}
