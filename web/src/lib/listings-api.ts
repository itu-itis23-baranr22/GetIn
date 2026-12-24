import { apiFetch } from '@/lib/api'
import { API_PREFIX } from '@/lib/env'
import type { JoinRequestStatus } from '@/lib/participation-api'

/** İlan uçları (backend: app/api/routers/listings.py, app/schemas/listing.py; #28, #30). */

export type Difficulty = 'beginner' | 'intermediate' | 'advanced'
export type JoinMode = 'approval_required' | 'open'
export type Audience = 'everyone' | 'verified_students' | 'one_university' | 'club_members'
export type CostType = 'free' | 'estimated'
export type ListingStatus =
  'draft' | 'under_review' | 'open' | 'full' | 'started' | 'completed' | 'cancelled'

/** Kullanıcıya gösterilen ilan durumu adları (ilan detayı, "My listings"). */
export const LISTING_STATUS_LABEL: Record<ListingStatus, string> = {
  draft: 'Draft',
  under_review: 'Under review',
  open: 'Open',
  full: 'Full · waitlist',
  started: 'Started',
  completed: 'Completed',
  cancelled: 'Cancelled',
}

export interface Trust {
  score: number | null
  ratingCount: number
  isNewMember: boolean
  oftenCancels: boolean
}

export interface UserSummary {
  id: string
  displayName: string
  photoUrl: string | null
  verifiedStudent: { universityId: string; universityName: string } | null
  trust: Trust
}

export interface LocationInput {
  lat: number
  lng: number
  address: string
}

export interface CostInput {
  type: CostType
  amountPerPerson?: number | null
}

/**
 * #171: en az katılımcı göstergesi, ör. "6 / 11 needed"; sayıya ulaşıldıysa "Minimum reached".
 * Kural yoksa null. Sayı `participantCount`'tan gelir (placesLeft'ten türetilmez).
 */
export function minimumLabel(listing: Pick<ListingDetail, 'minParticipants' | 'participantCount'>): string | null {
  if (listing.minParticipants === null) return null
  return listing.participantCount >= listing.minParticipants
    ? 'Minimum reached'
    : `${listing.participantCount} / ${listing.minParticipants} needed`
}

export interface ListingCreateInput {
  title: string
  categoryId: string
  description: string
  /** ISO 8601, saat dilimiyle: `2026-12-10T09:00:00+03:00`. */
  startTime: string
  durationMinutes: number
  location: LocationInput
  capacity: number
  /** #171: organizatör dahil en az kişi (2 – capacity); null = kural yok. Düzenlemede null kuralı kaldırır. */
  minParticipants?: number | null
  difficulty: Difficulty
  requirements: string | null
  cost: CostInput
  joinMode: JoinMode
  audience: Audience
  restrictedUniversityId: string | null
  /** Resmi kulüp etkinliği (FR-16): yalnızca kulübün yöneticisi; sonradan değiştirilemez. */
  clubId?: string | null
}

/** Yalnızca gönderilen alanlar değişir (`PATCH /listings/{id}`). */
export type ListingUpdateInput = Partial<Omit<ListingCreateInput, 'clubId'>>

export interface ListingDetail {
  id: string
  title: string
  category: { id: string; name: string }
  startTime: string
  durationMinutes: number
  /** Herkese gösterilen bölge; tam nokta değil (FR-13). */
  publicArea: {
    district: string
    city: string
    center: { lat: number; lng: number }
  }
  distanceKm: number | null
  capacity: number
  placesLeft: number
  waitlistOnly: boolean
  /** #171: başlangıca 3 saat kala bu sayıya ulaşılmazsa ilan kendiliğinden iptal edilir. */
  minParticipants: number | null
  /** #171: şu an sayılan kişi, organizatör + onaylı katılımcılar (kapasitedekiyle aynı sayım). */
  participantCount: number
  difficulty: Difficulty
  cost: {
    type: CostType
    amountPerPerson: number | null
    currency: 'TRY' | null
  }
  joinMode: JoinMode
  audience: Audience
  status: ListingStatus
  organizer: UserSummary
  club: { id: string; name: string; logoUrl: string | null } | null
  description: string
  /** Yalnızca organizatöre ve onaylı katılımcılara döner (FR-13, US-12). */
  exactLocation: LocationInput | null
  requirements: string | null
  restrictedUniversity: { id: string; name: string } | null
  viewer: {
    role: 'organizer' | 'participant' | 'applicant' | 'none'
    joinRequestId: string | null
    /** Backend `effective_status`: süresi geçmiş teklif/istek burada `expired` görünür. */
    joinRequestStatus: JoinRequestStatus | null
    /** Yalnızca otomatik moderasyon çıkarmasında dolu; organizatör çıkarmasında null. */
    removalReason?: string | null
  }
  moderationStatus: 'visible' | 'under_review' | 'removed'
  createdAt: string
  updatedAt: string
  cancelledAt: string | null
  /** #171: yalnızca sistemin iptalinde ("Not enough participants"); organizatörün gerekçesi gelmez. */
  cancelReason: string | null
}

export interface CancelListingResponse {
  listing: ListingDetail
  lateCancellation: boolean
  notifiedUsers: number
}

export interface University {
  id: string
  name: string
}

export function createListing(input: ListingCreateInput): Promise<ListingDetail> {
  return apiFetch<ListingDetail>(`${API_PREFIX}/listings`, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function getListing(id: string): Promise<ListingDetail> {
  return apiFetch<ListingDetail>(`${API_PREFIX}/listings/${encodeURIComponent(id)}`)
}

export function updateListing(id: string, input: ListingUpdateInput): Promise<ListingDetail> {
  return apiFetch<ListingDetail>(`${API_PREFIX}/listings/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    body: JSON.stringify(input),
  })
}

export function cancelListing(id: string, reason: string | null): Promise<CancelListingResponse> {
  return apiFetch<CancelListingResponse>(
    `${API_PREFIX}/listings/${encodeURIComponent(id)}/cancel`,
    {
      method: 'POST',
      body: JSON.stringify({ reason }),
    },
  )
}

export async function getUniversities(): Promise<University[]> {
  const page = await apiFetch<{ items: University[] }>(`${API_PREFIX}/universities`)
  return page.items
}

/** Açıklama metninin sınırları (backend: PARSE_TEXT_MIN, PARSE_TEXT_MAX; baştaki ve sondaki boşluklar sayılmaz). */
export const PARSE_TEXT_MIN = 10
export const PARSE_TEXT_MAX = 1000

/** Taslakta doldurulamayan alan adları (backend: DraftField). */
export type DraftField =
  | 'title'
  | 'categoryId'
  | 'description'
  | 'startDate'
  | 'startTimeOfDay'
  | 'startTime'
  | 'durationMinutes'
  | 'locationQuery'
  | 'capacity'
  | 'difficulty'
  | 'cost'

/**
 * Açıklamadan doldurulan form taslağı (US-27, FR-41). Hiçbir şey kaydedilmez; belirtilmeyen ya da
 * form kurallarına uymayan değer null gelir ve `unfilledFields`'ta yer alır.
 */
export interface ListingDraft {
  title: string | null
  categoryId: string | null
  /** Organizatörün kendi metni; backend açıklama uydurmaz. */
  description: string | null
  /** İstanbul tarihi: `2026-12-20`. */
  startDate: string | null
  /** İstanbul saati: `09:00`. */
  startTimeOfDay: string | null
  /** Yalnızca tarih ve saat belli ve gelecekteyse dolu (İstanbul saatli ISO 8601). */
  startTime: string | null
  durationMinutes: number | null
  /** Haritada aranacak yer adı; koordinat değil. */
  locationQuery: string | null
  capacity: number | null
  difficulty: Difficulty | null
  cost: { type: CostType; amountPerPerson: number | null; currency: 'TRY' | null } | null
  unfilledFields: DraftField[]
}

/** `POST /listings/parse-description`: 422 metin uzunluğu, 429 günlük sınır, 503 yapay zekâ yok. */
export function parseDescription(text: string): Promise<ListingDraft> {
  return apiFetch<ListingDraft>(`${API_PREFIX}/listings/parse-description`, {
    method: 'POST',
    body: JSON.stringify({ text }),
  })
}
