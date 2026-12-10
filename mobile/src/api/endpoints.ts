import { apiFetch } from './client';
import type {
  Attendance,
  AttendanceStatus,
  CategoryList,
  CurrentUser,
  Dispute,
  JoinRequestPage,
  ListingDetail,
  ListingPage,
  LoginRequest,
  PublicProfile,
  Rating,
  RatingTasks,
  RegisterRequest,
  TokenResponse,
  UpdateProfileRequest,
  UserSummaryPage,
} from './types';

/**
 * Mobilin kullandığı uçlar. Backend: app/api/routers/{auth,users,listings,participation,ratings}.py.
 * Yoklama, puanlama, itiraz ve engelleme #49 ile geldi; web karşılığı web/src/lib/ratings-api.ts.
 */

const id = encodeURIComponent;
const post = (body: unknown): RequestInit => ({ method: 'POST', body: JSON.stringify(body) });

export const DISPUTE_MIN = 10;
export const DISPUTE_MAX = 500;

// ───────── oturum ve profil ─────────

export function login(data: LoginRequest): Promise<TokenResponse> {
  return apiFetch<TokenResponse>('/auth/login', post(data));
}

export function register(data: RegisterRequest): Promise<TokenResponse> {
  return apiFetch<TokenResponse>('/auth/register', post(data));
}

export function logout(): Promise<void> {
  return apiFetch<void>('/auth/logout', { method: 'POST' });
}

export function getMe(): Promise<CurrentUser> {
  return apiFetch<CurrentUser>('/users/me');
}

export function updateMe(data: UpdateProfileRequest): Promise<CurrentUser> {
  return apiFetch<CurrentUser>('/users/me', { method: 'PATCH', body: JSON.stringify(data) });
}

export function getCategories(): Promise<CategoryList> {
  return apiFetch<CategoryList>('/categories');
}

export function getProfile(userId: string): Promise<PublicProfile> {
  return apiFetch<PublicProfile>(`/users/${id(userId)}`);
}

/** Engelleme (US-40); iki uç da idempotent. */
export function blockUser(userId: string): Promise<void> {
  return apiFetch<void>(`/users/${id(userId)}/block`, { method: 'PUT' });
}

export function unblockUser(userId: string): Promise<void> {
  return apiFetch<void>(`/users/${id(userId)}/block`, { method: 'DELETE' });
}

/** Engellediğim kullanıcılar, en son engellenen önce. */
export function getMyBlocks(): Promise<UserSummaryPage> {
  return apiFetch<UserSummaryPage>('/users/me/blocks?page=1&pageSize=50');
}

// ───────── etkinlikler ─────────

export function getListing(listingId: string): Promise<ListingDetail> {
  return apiFetch<ListingDetail>(`/listings/${id(listingId)}`);
}

/** Düzenlediğim ve tamamlanmış etkinlikler, en yenisi önce. */
export function getMyCompletedListings(): Promise<ListingPage> {
  return apiFetch<ListingPage>('/listings?organizer=me&status=completed&pageSize=50');
}

/** Onaylı katılımlarım (geçmiş dahil), başlangıca göre eskiden yeniye. */
export function getMyParticipations(): Promise<JoinRequestPage> {
  return apiFetch<JoinRequestPage>('/users/me/join-requests?status=approved&upcomingOnly=false&pageSize=100');
}

// ───────── yoklama, puanlama, no-show itirazı ─────────

const listingPath = (listingId: string) => `/listings/${id(listingId)}`;

/** Yalnızca organizatör (US-39). */
export function getAttendance(listingId: string): Promise<Attendance> {
  return apiFetch<Attendance>(`${listingPath(listingId)}/attendance`);
}

/** Yalnızca organizatör, bitişten sonraki 24 saat içinde (US-39). */
export function markAttendance(
  listingId: string,
  entries: { userId: string; status: Exclude<AttendanceStatus, 'unmarked'> }[],
): Promise<Attendance> {
  return apiFetch<Attendance>(`${listingPath(listingId)}/attendance`, {
    method: 'PUT',
    body: JSON.stringify({ entries }),
  });
}

/** Puanlayabileceğim katılımcılar (US-24). No-show işaretlenen 403 `NOT_AN_ATTENDEE` alır. */
export function getRatingTasks(listingId: string): Promise<RatingTasks> {
  return apiFetch<RatingTasks>(`${listingPath(listingId)}/ratings/mine`);
}

export function rateAttendee(listingId: string, rateeId: string, stars: number): Promise<Rating> {
  return apiFetch<Rating>(`${listingPath(listingId)}/ratings`, post({ rateeId, stars }));
}

/** No-show işaretlemesine itiraz (US-45); puanlama penceresi kapanana kadar bir kez. */
export function disputeNoShow(listingId: string, explanation: string): Promise<Dispute> {
  return apiFetch<Dispute>(`${listingPath(listingId)}/no-show-dispute`, post({ explanation }));
}
