import { apiFetch } from '@/lib/api'
import type { Category } from '@/lib/auth-api'
import { API_PREFIX } from '@/lib/env'
import type { Difficulty, ListingDetail, ListingStatus } from '@/lib/listings-api'

// Keşif ve arama (US-16, US-17, US-35; FR-18 – FR-21). Backend: GET /listings
// (app/api/routers/listings.py, app/services/listing_search.py). İlan detayı istemcisi #105'te.

/** `GET /listings` öğesi (sözleşme: ListingSummary): tam buluşma noktası yoktur (FR-13). */
export type ListingSummary = Pick<
  ListingDetail,
  | 'id'
  | 'title'
  | 'category'
  | 'startTime'
  | 'durationMinutes'
  | 'publicArea'
  | 'distanceKm'
  | 'capacity'
  | 'placesLeft'
  | 'waitlistOnly'
  | 'minParticipants'
  | 'participantCount'
  | 'difficulty'
  | 'cost'
  | 'joinMode'
  | 'audience'
  | 'status'
  | 'organizer'
  | 'club'
>

export interface ListingPage {
  page: number
  pageSize: number
  totalItems: number
  items: ListingSummary[]
}

export type RecommendationBasis = 'interests' | 'interests_and_history'

/** `GET /recommendations` yanıtı (US-26; FR-39, FR-40). */
export interface Recommendations {
  basis: RecommendationBasis
  items: ListingSummary[]
}

export const DIFFICULTIES: { value: Difficulty; label: string }[] = [
  { value: 'beginner', label: 'Beginner' },
  { value: 'intermediate', label: 'Intermediate' },
  { value: 'advanced', label: 'Advanced' },
]

export const DISTANCES_KM = [5, 10, 15, 25, 50]

export type View = 'list' | 'map'

/** Keşif sayfasının URL'deki durumu. Tarihler `YYYY-MM-DD` (İstanbul günü). */
export interface DiscoverFilters {
  q: string
  categories: string[]
  from: string
  to: string
  difficulty: Difficulty | ''
  freeOnly: boolean
  maxCost: string
  lat: number | null
  lng: number | null
  radiusKm: number | null
  view: View
  page: number
}

const DATE = /^\d{4}-\d{2}-\d{2}$/

function number(value: string | null): number | null {
  if (value === null || value.trim() === '') return null
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : null
}

/** URL sorgu parametrelerinden filtreler; geçersiz değerler yok sayılır. */
export function readFilters(params: URLSearchParams): DiscoverFilters {
  const difficulty = params.get('difficulty')
  const from = params.get('from') ?? ''
  const to = params.get('to') ?? ''
  const page = number(params.get('page'))
  return {
    q: params.get('q') ?? '',
    categories: params.getAll('category'),
    from: DATE.test(from) ? from : '',
    to: DATE.test(to) ? to : '',
    difficulty: DIFFICULTIES.some((item) => item.value === difficulty) ? (difficulty as Difficulty) : '',
    freeOnly: params.get('freeOnly') === 'true',
    maxCost: params.get('maxCost') ?? '',
    lat: number(params.get('lat')),
    lng: number(params.get('lng')),
    radiusKm: number(params.get('radiusKm')),
    view: params.get('view') === 'map' ? 'map' : 'list',
    page: page && page >= 1 ? Math.floor(page) : 1,
  }
}

/** Filtreleri URL'ye yazar; varsayılan değerler yazılmaz. */
export function writeFilters(filters: DiscoverFilters): URLSearchParams {
  const params = new URLSearchParams()
  if (filters.q.trim()) params.set('q', filters.q.trim())
  for (const id of filters.categories) params.append('category', id)
  if (filters.from) params.set('from', filters.from)
  if (filters.to) params.set('to', filters.to)
  if (filters.difficulty) params.set('difficulty', filters.difficulty)
  if (filters.freeOnly) params.set('freeOnly', 'true')
  if (filters.maxCost.trim()) params.set('maxCost', filters.maxCost.trim())
  if (filters.lat !== null && filters.lng !== null) {
    params.set('lat', String(filters.lat))
    params.set('lng', String(filters.lng))
  }
  if (filters.radiusKm !== null) params.set('radiusKm', String(filters.radiusKm))
  if (filters.view === 'map') params.set('view', 'map')
  if (filters.page > 1) params.set('page', String(filters.page))
  return params
}

/** Bir filtre (sayfa ve görünüm dışında) seçili mi? "Clear filters" için. */
export function hasFilters(filters: DiscoverFilters): boolean {
  return Boolean(
    filters.q.trim() ||
      filters.categories.length ||
      filters.from ||
      filters.to ||
      filters.difficulty ||
      filters.freeOnly ||
      filters.maxCost.trim() ||
      filters.radiusKm !== null,
  )
}

/** Etkin bir filtre: arama satırının altında etiket olarak görünür, ✕ ile `remove` uygulanır. */
export interface FilterChip {
  key: string
  label: string
  remove: Partial<DiscoverFilters>
}

/** `YYYY-MM-DD` → "10 Dec 2026" (yerel gün; saat dilimi kayması olmasın diye `Date(y, m, d)`). */
function shortDate(value: string): string {
  const [year, month, day] = value.split('-').map(Number)
  if (!year || !month || !day) return value
  return new Date(year, month - 1, day).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
}

/** Search dışındaki etkin filtreler, panel açmadan görülüp tek tek kaldırılabilsin diye. */
export function filterChips(filters: DiscoverFilters, categories: Category[]): FilterChip[] {
  const chips: FilterChip[] = filters.categories.map((id) => ({
    key: `category-${id}`,
    label: categories.find((category) => category.id === id)?.name ?? 'Category',
    remove: { categories: filters.categories.filter((item) => item !== id) },
  }))
  if (filters.from) chips.push({ key: 'from', label: `From ${shortDate(filters.from)}`, remove: { from: '' } })
  if (filters.to) chips.push({ key: 'to', label: `Until ${shortDate(filters.to)}`, remove: { to: '' } })
  if (filters.difficulty) {
    const label = DIFFICULTIES.find((item) => item.value === filters.difficulty)?.label ?? filters.difficulty
    chips.push({ key: 'difficulty', label, remove: { difficulty: '' } })
  }
  if (filters.radiusKm !== null) {
    chips.push({ key: 'radiusKm', label: `Within ${filters.radiusKm} km`, remove: { radiusKm: null } })
  }
  if (filters.freeOnly) chips.push({ key: 'freeOnly', label: 'Free only', remove: { freeOnly: false } })
  if (filters.maxCost.trim()) {
    chips.push({ key: 'maxCost', label: `Up to ₺${filters.maxCost.trim()}`, remove: { maxCost: '' } })
  }
  return chips
}

/** Search'e dokunmadan diğer tüm filtreleri kaldırır (etiketlerdeki "Clear all"). */
export const NO_PANEL_FILTERS: Partial<DiscoverFilters> = {
  categories: [],
  from: '',
  to: '',
  difficulty: '',
  freeOnly: false,
  maxCost: '',
  radiusKm: null,
}

/** Search dışındaki etkin filtre sayısı (keşifteki "Filters" düğmesinin rozeti). */
export function activeFilterCount(filters: DiscoverFilters): number {
  return filterChips(filters, []).length
}

/** Listede 20, haritada 100 ilan istenir (backend sınırı 100). */
export const PAGE_SIZE: Record<View, number> = { list: 20, map: 100 }

/** Filtrelerden `GET /listings` sorgusu. Gün sınırları İstanbul saatiyle (+03:00) gider. */
export function searchQuery(filters: DiscoverFilters): URLSearchParams {
  const query = new URLSearchParams()
  if (filters.q.trim()) query.set('q', filters.q.trim())
  for (const id of filters.categories) query.append('category', id)
  if (filters.from) query.set('from', `${filters.from}T00:00:00+03:00`)
  if (filters.to) query.set('to', `${filters.to}T23:59:59+03:00`)
  if (filters.difficulty) query.append('difficulty', filters.difficulty)
  if (filters.freeOnly) query.set('freeOnly', 'true')
  if (filters.maxCost.trim()) query.set('maxCost', filters.maxCost.trim())
  // Nokta varsa mesafeler hep gelir; yarıçap yalnızca seçilince süzer (FR-13.2: ilçe merkezinden).
  if (filters.lat !== null && filters.lng !== null) {
    query.set('lat', String(filters.lat))
    query.set('lng', String(filters.lng))
    if (filters.radiusKm !== null) query.set('radiusKm', String(filters.radiusKm))
  }
  const page = filters.view === 'map' ? 1 : filters.page
  query.set('page', String(page))
  query.set('pageSize', String(PAGE_SIZE[filters.view]))
  return query
}

export function searchListings(filters: DiscoverFilters, signal?: AbortSignal): Promise<ListingPage> {
  return apiFetch<ListingPage>(`${API_PREFIX}/listings?${searchQuery(filters)}`, { signal })
}

/**
 * Kullanıcının kendi ilanları (US-35): `organizer=me` her durumu döndürür, en yenisi önce;
 * `status` (etkin durum) yalnızca `organizer=me` ile kabul edilir.
 */
export function getMyListings(
  { status, page, pageSize }: { status: ListingStatus | null; page: number; pageSize: number },
  signal?: AbortSignal,
): Promise<ListingPage> {
  const query = new URLSearchParams({ organizer: 'me' })
  if (status) query.set('status', status)
  query.set('page', String(page))
  query.set('pageSize', String(pageSize))
  return apiFetch<ListingPage>(`${API_PREFIX}/listings?${query}`, { signal })
}

/** Oturum açmış kullanıcı için en fazla 10 önerilen ilan (US-26; FR-39, FR-40). */
export function getRecommendations(signal?: AbortSignal): Promise<Recommendations> {
  return apiFetch<Recommendations>(`${API_PREFIX}/recommendations`, { signal })
}

/** "Sat 12 Dec, 09:00" (İstanbul saati). */
export function formatStart(iso: string): string {
  return new Date(iso).toLocaleString('en-GB', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'Europe/Istanbul',
  })
}

export function costLabel(cost: ListingSummary['cost']): string {
  if (cost.type === 'free') return 'Free'
  return cost.amountPerPerson !== null ? `₺${cost.amountPerPerson} est.` : 'Paid'
}
