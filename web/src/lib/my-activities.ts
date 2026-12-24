import { getMyListings, type ListingSummary } from '@/lib/discover'
import type { ListingStatus } from '@/lib/listings-api'
import {
  ACTIVE_STATUSES,
  getMyJoinRequests,
  type JoinRequest,
  type JoinRequestStatus,
} from '@/lib/participation-api'

// "My activities" (#166): katıldığım ve düzenlediğim etkinlikler tek sayfada, yaklaşan ve geçmiş.
// Mobildeki referans: mobile/src/app/(tabs)/my-activities.tsx. Backend değişikliği gerekmez:
// GET /listings?organizer=me ve GET /users/me/join-requests?upcomingOnly=false.

/** İki uçta da sayfa başına en fazla 100 öğe (backend PageSizeQuery, le=100). */
const PAGE_SIZE = 100
/** Sonsuz döngüye karşı üst sınır: 100 × 50 = 5 000 öğe. */
const MAX_PAGES = 50

export type ActivityRole = 'organizer' | 'participant'
export type ActivitySection = 'upcoming' | 'past' | 'cancelled'
export type ActivityFilter = 'all' | 'joined' | 'organized'

export interface Activity {
  /** İlan kimliği; aynı ilan listede bir kez yer alır. */
  id: string
  title: string
  startTime: string
  listingStatus: ListingStatus
  role: ActivityRole
  /** Yalnızca katılımcı için: isteğin durumu. */
  requestStatus: JoinRequestStatus | null
  waitlistPosition: number | null
  offerExpiresAt: string | null
}

export interface MyActivities {
  upcoming: Activity[]
  past: Activity[]
  cancelled: Activity[]
}

// Bölüm ilan durumuna göre belirlenir. `upcomingOnly=true` başlamış etkinlikleri dışarıda
// bıraktığı için kullanılmaz; "started" da yaklaşan bölümünde kalır. İptal edilenler gelecek
// tarihli olabileceğinden "Past" altında değil ayrı "Cancelled" bölümünde gösterilir. Taslaklar gösterilmez.
const UPCOMING: readonly ListingStatus[] = ['under_review', 'open', 'full', 'started']
const PAST: readonly ListingStatus[] = ['completed']
const CANCELLED: readonly ListingStatus[] = ['cancelled']

export function sectionOf(status: ListingStatus): ActivitySection | null {
  if (UPCOMING.includes(status)) return 'upcoming'
  if (PAST.includes(status)) return 'past'
  if (CANCELLED.includes(status)) return 'cancelled'
  return null
}

interface Paged<T> {
  totalItems: number
  items: T[]
}

/** Bir ucun tüm sayfalarını sırayla çeker. */
export async function fetchAllPages<T>(
  load: (page: number, pageSize: number) => Promise<Paged<T>>,
): Promise<T[]> {
  const all: T[] = []
  for (let page = 1; page <= MAX_PAGES; page++) {
    const result = await load(page, PAGE_SIZE)
    all.push(...result.items)
    if (result.items.length === 0 || page * PAGE_SIZE >= result.totalItems) break
  }
  return all
}

function fromListing(listing: ListingSummary): Activity {
  return {
    id: listing.id,
    title: listing.title,
    startTime: listing.startTime,
    listingStatus: listing.status,
    role: 'organizer',
    requestStatus: null,
    waitlistPosition: null,
    offerExpiresAt: null,
  }
}

function fromRequest(request: JoinRequest): Activity {
  return {
    id: request.listing.id,
    title: request.listing.title,
    startTime: request.listing.startTime,
    listingStatus: request.listing.status,
    role: 'participant',
    requestStatus: request.status,
    waitlistPosition: request.waitlistPosition,
    offerExpiresAt: request.offer?.expiresAt ?? null,
  }
}

/** Aynı ilanda birden çok istek olursa en ileri durumdaki kalır. */
const REQUEST_RANK: Partial<Record<JoinRequestStatus, number>> = {
  approved: 4,
  offered: 3,
  waitlisted: 2,
  pending: 1,
}

/**
 * İlanları ve istekleri tek listede birleştirir: aynı ilan bir kez çıkar, organizatörlük önce
 * gelir. Yaklaşanlar en yakın önce, geçmişler en yeni önce sıralanır.
 */
export function buildActivities(listings: ListingSummary[], requests: JoinRequest[]): MyActivities {
  const byId = new Map<string, Activity>()
  for (const listing of listings) {
    if (sectionOf(listing.status)) byId.set(listing.id, fromListing(listing))
  }
  for (const request of requests) {
    // Yalnızca hâlâ geçerli istekler: reddedilen, çekilen, çıkarılan ve süresi dolanlar gösterilmez.
    if (!ACTIVE_STATUSES.includes(request.status) || !sectionOf(request.listing.status)) continue
    const existing = byId.get(request.listing.id)
    if (existing?.role === 'organizer') continue
    const rank = (activity: Activity | undefined) =>
      activity?.requestStatus ? (REQUEST_RANK[activity.requestStatus] ?? 0) : 0
    const candidate = fromRequest(request)
    if (!existing || rank(candidate) > rank(existing)) byId.set(candidate.id, candidate)
  }

  const time = (activity: Activity) => Date.parse(activity.startTime)
  const all = [...byId.values()]
  return {
    upcoming: all
      .filter((activity) => sectionOf(activity.listingStatus) === 'upcoming')
      .sort((a, b) => time(a) - time(b)),
    past: all
      .filter((activity) => sectionOf(activity.listingStatus) === 'past')
      .sort((a, b) => time(b) - time(a)),
    cancelled: all
      .filter((activity) => sectionOf(activity.listingStatus) === 'cancelled')
      .sort((a, b) => time(b) - time(a)),
  }
}

export function filterActivities(activities: Activity[], filter: ActivityFilter): Activity[] {
  if (filter === 'joined') return activities.filter((activity) => activity.role === 'participant')
  if (filter === 'organized') return activities.filter((activity) => activity.role === 'organizer')
  return activities
}

/**
 * Tüm ilanları ve etkin istekleri çeker. İlan iptal edilince istekler kendi durumunda kalır
 * (backend listing_service.cancel_without_check yalnızca ilanı değiştirir); iptal, yanıttaki
 * `listing.status` ile anlaşılır.
 */
export async function loadMyActivities(signal?: AbortSignal): Promise<MyActivities> {
  const [listings, requests] = await Promise.all([
    fetchAllPages((page, pageSize) => getMyListings({ status: null, page, pageSize }, signal)),
    fetchAllPages((page, pageSize) =>
      getMyJoinRequests({ statuses: [...ACTIVE_STATUSES], upcomingOnly: false, page, pageSize }),
    ),
  ])
  return buildActivities(listings, requests)
}

const REQUEST_LABEL: Partial<Record<JoinRequestStatus, string>> = {
  approved: 'Approved',
  pending: 'Waiting for approval',
  waitlisted: 'Waitlisted',
  offered: 'Spot offered',
}

/** Öğenin etiketleri (#166): rol ya da istek durumu, geçmişte de sonuç. */
export function activityLabels(activity: Activity): string[] {
  const labels: string[] = []
  if (activity.role === 'organizer') labels.push('You organize')
  if (activity.listingStatus === 'completed') labels.push('Completed')
  else if (activity.listingStatus === 'cancelled') labels.push('Cancelled')
  else if (activity.role === 'participant' && activity.requestStatus) {
    labels.push(REQUEST_LABEL[activity.requestStatus] ?? activity.requestStatus)
  }
  return labels
}
