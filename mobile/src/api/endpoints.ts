import { apiFetch } from './client';
import type {
  VerifiedStudentBadge,
  Attendance,
  AttendanceStatus,
  BoardMessage,
  CategoryList,
  CurrentUser,
  Dispute,
  JoinRequest,
  JoinRequestPage,
  JoinRequestStatus,
  ListingDetail,
  ListingPage,
  NotificationGroup,
  NotificationPage,
  ParticipantList,
  LoginRequest,
  MessageList,
  PublicProfile,
  Rating,
  RatingTasks,
  Recommendations,
  RegisterRequest,
  ReportInput,
  TokenResponse,
  UpdateProfileRequest,
  UserSummaryPage,
  WithdrawResponse,
} from './types';
import type { ListingDraft } from '../listing-draft';
import type { ListingInput } from '../listing-form';

/**
 * Mobilin kullandığı uçlar. Backend: app/api/routers/{auth,users,listings,participation,ratings}.py.
 * Yoklama, puanlama, itiraz ve engelleme #49 ile geldi; web karşılığı web/src/lib/ratings-api.ts.
 */

const id = encodeURIComponent;
const post = (body: unknown): RequestInit => ({ method: 'POST', body: JSON.stringify(body) });

export const DISPUTE_MIN = 10;
export const DISPUTE_MAX = 500;
export const REPORT_COMMENT_MAX = 500;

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

export const PHOTO_MAX_BYTES = 5 * 1024 * 1024;
export const PHOTO_MIME_TYPES = ['image/jpeg', 'image/png'] as const;

export type PhotoAssetInput = {
  uri: string;
  mimeType?: string | null;
  fileName?: string | null;
};

/**
 * Profil fotoğrafını yükler ya da değiştirir (#167): JPEG veya PNG, en fazla 5 MB, alan adı "file".
 * Sunucu resmi 256×256 JPEG'e çevirip güncel kullanıcıyı döner.
 */
export function uploadPhoto(asset: PhotoAssetInput): Promise<CurrentUser> {
  const rawType = asset.mimeType?.toLowerCase();
  const isPng = rawType === 'image/png' || asset.fileName?.toLowerCase().endsWith('.png') || asset.uri.toLowerCase().endsWith('.png');
  const type = isPng ? 'image/png' : 'image/jpeg';
  const name = asset.fileName ?? (isPng ? 'profile.png' : 'profile.jpg');
  const form = new FormData();
  form.append('file', { uri: asset.uri, name, type } as unknown as Blob);
  return apiFetch<CurrentUser>('/users/me/photo', { method: 'PUT', body: form });
}

/** Profil fotoğrafını siler (#167); photoUrl null olur. */
export function deletePhoto(): Promise<void> {
  return apiFetch<void>('/users/me/photo', { method: 'DELETE' });
}

/** Hesabı siler (US-06; FR-06). Onay için şu anki şifre gerekir; yanlışsa 422 `password` alan hatası.
 * Başarılı olunca (204) bu oturumun token'ı ve cihazın push token'ları sunucuda geçersizdir. */
export function deleteMe(password: string): Promise<void> {
  return apiFetch<void>('/users/me', { method: 'DELETE', body: JSON.stringify({ password }) });
}

/** Okul adresine 24 saat geçerli doğrulama linki gönderir (US-07); eski linkler geçersiz olur. */
export function requestStudentVerification(email: string): Promise<{ email: string; expiresAt: string }> {
  return apiFetch('/users/me/student-verification', post({ email }));
}

/** Linkteki token'ı onaylar; giriş gerekmez. Geçersiz ya da kullanılmış linkte 400 VERIFICATION_TOKEN_INVALID. */
export function confirmStudentVerification(token: string): Promise<{ verifiedStudent: VerifiedStudentBadge; verifiedAt: string }> {
  return apiFetch('/student-verification/confirm', post({ token }));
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

// ───────── şikâyet (US-29) ─────────

/** Aynı hedefi yeniden şikâyet etmek 409 ALREADY_EXISTS döner. */
export function createReport(input: ReportInput): Promise<void> {
  return apiFetch<void>('/reports', post(input));
}

// ───────── etkinlikler ─────────

export function getListing(listingId: string): Promise<ListingDetail> {
  return apiFetch<ListingDetail>(`/listings/${id(listingId)}`);
}

// ───────── ilan oluşturma, düzenleme, iptal (US-09 – US-11) ─────────

export function createListing(input: ListingInput): Promise<ListingDetail> {
  return apiFetch<ListingDetail>('/listings', post(input));
}

/** Yalnızca değişen alanlar gönderilir; tarih, saat ya da yer değişirse katılımcılara bildirim gider. */
export function updateListing(listingId: string, input: Partial<ListingInput>): Promise<ListingDetail> {
  return apiFetch<ListingDetail>(`/listings/${id(listingId)}`, { method: 'PATCH', body: JSON.stringify(input) });
}

/** `lateCancellation`: başlangıca 24 saatten az kala iptal, organizatörün güven puanını etkiler. */
export function cancelListing(
  listingId: string,
  reason: string | null,
): Promise<{ listing: ListingDetail; lateCancellation: boolean; notifiedUsers: number }> {
  return apiFetch(`/listings/${id(listingId)}/cancel`, post({ reason }));
}

/** Açıklamadan form taslağı (US-27). Hiçbir şey kaydedilmez; günde 20 istek (429), yapay zekâ yoksa 503. */
export function parseDescription(text: string): Promise<ListingDraft> {
  return apiFetch<ListingDraft>('/listings/parse-description', post({ text }));
}

export function getUniversities(): Promise<{ items: { id: string; name: string; domains: string[] }[] }> {
  return apiFetch('/universities');
}

/** Keşif ve arama (US-16, US-17, US-35); sorgu `discover.ts` içindeki `searchQuery` ile kurulur. */
export function searchListings(query: string): Promise<ListingPage> {
  return apiFetch<ListingPage>(`/listings?${query}`);
}

/** Oturum açmış kullanıcı için en fazla 10 önerilen ilan (US-26; FR-39, FR-40). */
export function getRecommendations(): Promise<Recommendations> {
  return apiFetch<Recommendations>('/recommendations');
}

/** Düzenlediğim tüm ilanlar (her durumda), en yenisi önce. */
export function getMyListings(): Promise<ListingPage> {
  return apiFetch<ListingPage>('/listings?organizer=me&pageSize=50');
}

/** İsteklerim ve katılımlarım; başlangıca göre, en yakını önce. */
export function getMyJoinRequests(
  options: { statuses?: JoinRequestStatus[]; upcomingOnly?: boolean } = {},
): Promise<JoinRequestPage> {
  const search = new URLSearchParams();
  for (const status of options.statuses ?? []) search.append('status', status);
  search.set('upcomingOnly', String(options.upcomingOnly ?? true));
  search.set('pageSize', '100');
  return apiFetch<JoinRequestPage>(`/users/me/join-requests?${search.toString()}`);
}

// ───────── katılım (US-18 – US-21, US-36; app/api/routers/participation.py) ─────────

export const JOIN_MESSAGE_MAX = 300;

/** Sonuç: onay gerekiyorsa `pending`, açık ilanda `approved`, doluysa `waitlisted`. */
export function sendJoinRequest(listingId: string, message: string | null): Promise<JoinRequest> {
  return apiFetch<JoinRequest>(`/listings/${id(listingId)}/join-requests`, post({ message }));
}

/** Yalnızca organizatör; bekleyen istekler ve bekleme listesi, alınma sırasına göre. */
export function getListingJoinRequests(listingId: string): Promise<JoinRequestPage> {
  return apiFetch<JoinRequestPage>(
    `/listings/${id(listingId)}/join-requests?status=pending&status=waitlisted&status=offered&pageSize=100`,
  );
}

/** Yalnızca organizatör ve onaylı katılımcılar. */
export function getParticipants(listingId: string): Promise<ParticipantList> {
  return apiFetch<ParticipantList>(`/listings/${id(listingId)}/participants`);
}

function requestAction<T>(requestId: string, path: string, body?: unknown): Promise<T> {
  return apiFetch<T>(`/join-requests/${id(requestId)}/${path}`, {
    method: 'POST',
    ...(body !== undefined && { body: JSON.stringify(body) }),
  });
}

export const approveJoinRequest = (requestId: string) => requestAction<JoinRequest>(requestId, 'approve');
export const rejectJoinRequest = (requestId: string) => requestAction<JoinRequest>(requestId, 'reject', { reason: null });
export const removeParticipant = (requestId: string) => requestAction<JoinRequest>(requestId, 'remove', { reason: null });
/** İsteği geri çekme ya da etkinlikten ayrılma (US-21). */
export const withdrawJoinRequest = (requestId: string) => requestAction<WithdrawResponse>(requestId, 'withdraw');
export const acceptOffer = (requestId: string) => requestAction<JoinRequest>(requestId, 'offer/accept');
export const declineOffer = (requestId: string) => requestAction<JoinRequest>(requestId, 'offer/decline');

// ───────── mesaj panosu (US-23, US-37; app/api/routers/board.py) ─────────

/** Backend kuralı: kırpıldıktan sonra en fazla 1000 karakter. */
export const MESSAGE_MAX = 1000;
/** Backend'in bir istekte döndürdüğü en fazla mesaj. */
export const MESSAGE_PAGE_SIZE = 100;

export function listMessages(listingId: string, params: { after?: string; changedSince?: string }): Promise<MessageList> {
  const search = new URLSearchParams({ ...params, limit: String(MESSAGE_PAGE_SIZE) });
  return apiFetch<MessageList>(`/listings/${id(listingId)}/messages?${search.toString()}`);
}

export function postMessage(listingId: string, body: string): Promise<BoardMessage> {
  return apiFetch<BoardMessage>(`/listings/${id(listingId)}/messages`, post({ body }));
}

export function deleteMessage(listingId: string, messageId: string): Promise<void> {
  return apiFetch<void>(`/listings/${id(listingId)}/messages/${id(messageId)}`, { method: 'DELETE' });
}

// ───────── bildirimler (US-22; app/api/routers/notifications.py) ─────────

export type PushPreference = { type: string; enabled: boolean };

/** Tür başına push açık/kapalı (US-38); listede olmayan türler açıktır. */
export function getNotificationPreferences(): Promise<{ push: PushPreference[] }> {
  return apiFetch('/users/me/notification-preferences');
}

export function putNotificationPreferences(push: PushPreference[]): Promise<{ push: PushPreference[] }> {
  return apiFetch('/users/me/notification-preferences', { method: 'PUT', body: JSON.stringify({ push }) });
}

/** Bu cihazın Expo push token'ını oturumdaki kullanıcıya kaydeder. */
export function registerPushToken(token: string, platform: 'android' | 'ios'): Promise<void> {
  return apiFetch('/users/me/push-tokens', post({ token, platform }));
}

export function deletePushToken(token: string): Promise<void> {
  return apiFetch(`/users/me/push-tokens/${encodeURIComponent(token)}`, { method: 'DELETE' });
}

/** Bildirim grupları ve sekme sırası (#165). */
export const NOTIFICATION_GROUPS: { value: NotificationGroup; label: string }[] = [
  { value: 'requests', label: 'Requests' },
  { value: 'activities', label: 'Activities' },
  { value: 'messages', label: 'Messages' },
  { value: 'ratings', label: 'Ratings' },
  { value: 'account', label: 'Account & moderation' },
];

export function getNotifications(group?: NotificationGroup): Promise<NotificationPage> {
  const search = new URLSearchParams();
  if (group) search.set('group', group);
  search.set('page', '1');
  search.set('pageSize', '50');
  return apiFetch<NotificationPage>(`/notifications?${search.toString()}`);
}

export function markNotificationRead(notificationId: string): Promise<void> {
  return apiFetch<void>(`/notifications/${id(notificationId)}/read`, { method: 'POST' });
}

export function markAllNotificationsRead(): Promise<void> {
  return apiFetch<void>('/notifications/read-all', { method: 'POST' });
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
