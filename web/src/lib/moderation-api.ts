import { apiFetch } from '@/lib/api'
import { API_PREFIX } from '@/lib/env'

// Şikayet ve moderasyon paneli istemcisi (US-29, US-30, US-31, US-33, US-41, US-45; FR-46 – FR-52).
// Backend: app/api/routers/moderation.py, universities.py; itiraz kararı #104'te.

/** Backend'in karar gerekçesi sınırı (CaseDecision, SuspensionRequest ve diğerleri: 1–500). */
export const REASON_MAX = 500
/** Şikayet açıklaması sınırı (ReportCreate.comment). */
export const COMMENT_MAX = 500

export interface UserRef {
  id: string
  displayName: string
  photoUrl?: string | null
}

export interface Page<T> {
  page: number
  pageSize: number
  totalItems: number
  items: T[]
}

// ───────── şikayet (US-29) ─────────

export type ReportTarget = 'listing' | 'message' | 'user'
export type ReportReason = 'spam' | 'harassment' | 'unsafe_behaviour' | 'fake_listing' | 'other'

export const REPORT_REASONS: { value: ReportReason; label: string }[] = [
  { value: 'spam', label: 'Spam' },
  { value: 'harassment', label: 'Harassment' },
  { value: 'unsafe_behaviour', label: 'Unsafe behaviour' },
  { value: 'fake_listing', label: 'Fake listing' },
  { value: 'other', label: 'Other' },
]

export interface ReportInput {
  targetType: ReportTarget
  targetId: string
  reason: ReportReason
  comment: string | null
}

export function createReport(input: ReportInput): Promise<{ id: string; status: string }> {
  return apiFetch(`${API_PREFIX}/reports`, { method: 'POST', body: JSON.stringify(input) })
}

// ───────── kuyruk (US-30, US-31, US-33, US-45) ─────────

export type QueueKind = 'report' | 'flagged_content' | 'club_request' | 'no_show_dispute'
export type QueueStatus = 'open' | 'resolved'
export type SubjectType = 'listing' | 'message' | 'bio' | 'user' | 'club' | 'no_show'
export type FlagSource = 'gemini' | 'keyword_fallback' | 'gemini_recheck'
export type ModerationAction =
  | 'restore'
  | 'remove'
  | 'approve'
  | 'reject'
  | 'accept'
  | 'suspend'
  | 'ban'

/** Bir şikayet (US-30-S1). Hesabı silinen şikayetçide `reporter` null. */
export interface QueueReport {
  id: string
  reporter: UserRef | null
  reason: ReportReason
  comment: string | null
  createdAt: string
}

export interface QueueItem {
  id: string
  kind: QueueKind
  status: QueueStatus
  subject: { type: SubjectType; id: string; preview: string }
  concernedUser: UserRef | null
  /** Şikayet nedeni, moderasyon sınıfı ya da itiraz metni. */
  reason: string
  /** İçeriği işaretleyen kontrol (yalnızca `flagged_content`; diğerlerinde null, #112). */
  source?: FlagSource | null
  reportCount: number
  /** Şikayetler, en eskiden yeniye; şikayet dışındaki türlerde boş. */
  reports: QueueReport[]
  availableActions: ModerationAction[]
  decision: ModerationAction | null
  decisionReason: string | null
  createdAt: string
}

export const KIND_LABEL: Record<QueueKind, string> = {
  report: 'User report',
  flagged_content: 'AI flag',
  club_request: 'Club request',
  no_show_dispute: 'No-show dispute',
}

export const SUBJECT_LABEL: Record<SubjectType, string> = {
  listing: 'Listing',
  message: 'Message',
  bio: 'Profile bio',
  user: 'User',
  club: 'Club',
  no_show: 'No-show',
}

/** Liste ve ayrıntı başlığı: "AI flag · Listing", "Club request". */
export function caseTitle(item: QueueItem): string {
  if (item.kind === 'club_request' || item.kind === 'no_show_dispute') return KIND_LABEL[item.kind]
  return `${KIND_LABEL[item.kind]} · ${SUBJECT_LABEL[item.subject.type]}`
}

/** Şikayet nedenleri ve moderasyon sınıfları (FR-44) için okunur ad; bilinmeyen değer aynen kalır. */
const REASON_LABEL: Record<string, string> = {
  ...Object.fromEntries(REPORT_REASONS.map((reason) => [reason.value, reason.label])),
  harassment_or_hate: 'Harassment or hate',
  sexual: 'Sexual content',
  dangerous: 'Dangerous content',
}

export function reasonLabel(reason: string): string {
  return REASON_LABEL[reason] ?? reason
}

const SOURCE_LABEL: Record<FlagSource, string> = {
  gemini: 'Gemini',
  keyword_fallback: 'Keyword fallback',
  gemini_recheck: 'Gemini recheck',
}

export function sourceLabel(source: FlagSource): string {
  return SOURCE_LABEL[source]
}

export interface QueueQuery {
  kind: QueueKind | null
  status: QueueStatus
  page: number
  pageSize?: number
}

export function getQueue({ kind, status, page, pageSize = 20 }: QueueQuery): Promise<Page<QueueItem>> {
  const query = new URLSearchParams({ status, page: String(page), pageSize: String(pageSize) })
  if (kind) query.set('kind', kind)
  return apiFetch(`${API_PREFIX}/moderation/queue?${query}`)
}

function post<T>(path: string, body: unknown, method = 'POST'): Promise<T> {
  return apiFetch<T>(`${API_PREFIX}${path}`, { method, body: JSON.stringify(body) })
}

/** FR-49: içeriği geri getir veya kaldır. */
export function decideCase(caseId: string, action: 'restore' | 'remove', reason: string) {
  return post<QueueItem>(`/moderation/cases/${caseId}/decision`, { action, reason })
}

/** FR-51, US-33: `clubId` kuyruk öğesinin `subject.id`'sidir. */
export function decideClubRequest(clubId: string, decision: 'approve' | 'reject', reason: string) {
  return post<unknown>(`/moderation/club-requests/${clubId}/decision`, { decision, reason })
}

/** FR-57, US-45: `disputeId` kuyruk öğesinin `subject.id`'sidir. Backend'de #104 ile gelir. */
export function decideDispute(disputeId: string, decision: 'accept' | 'reject', reason: string) {
  return post<unknown>(`/moderation/disputes/${disputeId}/decision`, { decision, reason })
}

export type SuspensionInput =
  | { type: 'temporary'; until: string; reason: string }
  | { type: 'permanent'; reason: string }

/** FR-50: süreli askı ya da kalıcı yasak. */
export function suspendUser(userId: string, input: SuspensionInput) {
  return post<{ status: 'suspended' | 'banned'; until: string | null; cancelledListings: number }>(
    `/moderation/users/${userId}/suspension`,
    input,
    'PUT',
  )
}

/** Askıdaki ya da yasaklı kullanıcı (FR-50.3); `until` ban'de null. */
export interface SuspendedUser {
  user: UserRef
  status: 'suspended' | 'banned'
  until: string | null
  reason: string | null
  decidedBy: UserRef | null
  decidedAt: string | null
}

export function getSuspensions(page: number, pageSize = 20): Promise<Page<SuspendedUser>> {
  return apiFetch(`${API_PREFIX}/moderation/suspensions?page=${page}&pageSize=${pageSize}`)
}

/** FR-50.3: askıyı veya yasağı kaldırır. Backend gerekçe almaz. */
export function reinstateUser(userId: string): Promise<void> {
  return apiFetch(`${API_PREFIX}/moderation/users/${userId}/suspension`, { method: 'DELETE' })
}

// ───────── üniversite alan adları (US-41, FR-52) ─────────

export interface UniversityDomain {
  id: string
  domain: string
  university: { id: string; name: string }
}

export interface University {
  id: string
  name: string
  domains: string[]
}

export type DomainInput =
  | { domain: string; universityId: string }
  | { domain: string; universityName: string }

export async function getDomains(): Promise<UniversityDomain[]> {
  const list = await apiFetch<{ items: UniversityDomain[] }>(`${API_PREFIX}/moderation/university-domains`)
  return list.items
}

export async function getUniversities(): Promise<University[]> {
  const list = await apiFetch<{ items: University[] }>(`${API_PREFIX}/universities`)
  return list.items
}

export function addDomain(input: DomainInput): Promise<UniversityDomain> {
  return post(`/moderation/university-domains`, input)
}

export function removeDomain(domainId: string): Promise<void> {
  return apiFetch(`${API_PREFIX}/moderation/university-domains/${domainId}`, { method: 'DELETE' })
}

// ───────── anahtar kelimeler (FR-46) ve işlem kaydı (NFR-20) ─────────

export type KeywordCategory = 'spam' | 'harassment_or_hate' | 'sexual' | 'dangerous'

export const KEYWORD_CATEGORIES: { value: KeywordCategory; label: string }[] = [
  { value: 'spam', label: 'Spam' },
  { value: 'harassment_or_hate', label: 'Harassment or hate' },
  { value: 'sexual', label: 'Sexual content' },
  { value: 'dangerous', label: 'Dangerous content' },
]

export interface Keyword {
  id: string
  keyword: string
  category: KeywordCategory
  createdAt: string
}

export function getKeywords(page: number, pageSize = 50): Promise<Page<Keyword>> {
  return apiFetch(`${API_PREFIX}/moderation/keywords?page=${page}&pageSize=${pageSize}`)
}

export function addKeyword(keyword: string, category: KeywordCategory): Promise<Keyword> {
  return post(`/moderation/keywords`, { keyword, category })
}

export function removeKeyword(keywordId: string): Promise<void> {
  return apiFetch(`${API_PREFIX}/moderation/keywords/${keywordId}`, { method: 'DELETE' })
}

export interface AuditEntry {
  id: string
  moderator: UserRef | null
  action: string
  targetType: string
  targetId: string
  reason: string | null
  createdAt: string
}

export function getAuditLog(page: number, pageSize = 20): Promise<Page<AuditEntry>> {
  return apiFetch(`${API_PREFIX}/moderation/audit-log?page=${page}&pageSize=${pageSize}`)
}

/** Panodaki tarih biçimi: "28 Nov 2026, 09:00" (İstanbul saati). */
export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'Europe/Istanbul',
  })
}

/** Gerekçe: boşluklar kırpılır; boşsa ya da sınırı aşarsa hata mesajı döner. */
export function validateReason(reason: string): string | null {
  const text = reason.trim()
  if (!text) return 'Give a reason for your decision.'
  if (text.length > REASON_MAX) return `The reason can have at most ${REASON_MAX} characters.`
  return null
}
