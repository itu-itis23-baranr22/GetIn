import type {
  Audience,
  Difficulty,
  JoinMode,
  ListingCreateInput,
  ListingDetail,
  ListingUpdateInput,
} from '@/lib/listings-api'

/** İlan formunun sınırları (backend: app/schemas/listing.py). */
export const TITLE_MIN = 3
export const TITLE_MAX = 100
export const DESCRIPTION_MAX = 2000
export const REQUIREMENTS_MAX = 500
export const ADDRESS_MAX = 200
export const DURATION_MIN = 15
export const DURATION_MAX = 1440
export const CAPACITY_MIN = 2
export const CAPACITY_MAX = 100
export const REASON_MAX = 300

export const DIFFICULTY_LABEL: Record<Difficulty, string> = {
  beginner: 'Beginner',
  intermediate: 'Intermediate',
  advanced: 'Advanced',
}

export const JOIN_MODE_LABEL: Record<JoinMode, string> = {
  approval_required: 'I approve each request',
  open: 'Anyone can join right away',
}

export const AUDIENCE_LABEL: Record<Exclude<Audience, 'club_members'>, string> = {
  everyone: 'Everyone',
  verified_students: 'Verified students only',
  one_university: 'Students of one university',
}

/** Form alanlarının metin hâlleri: tarayıcı girdileri her zaman metindir. */
export interface ListingFormValues {
  title: string
  categoryId: string
  description: string
  /**
   * Başlangıç, İstanbul saatiyle: `2026-12-10T09:00`. Tarih ve saat ayrı girilir; biri henüz
   * seçilmediyse o parça boştur (`2026-12-10T`, `T09:00`), ikisi de boşsa değer `''`.
   */
  start: string
  durationMinutes: string
  capacity: string
  difficulty: Difficulty
  requirements: string
  costType: 'free' | 'estimated'
  costAmount: string
  joinMode: JoinMode
  audience: Exclude<Audience, 'club_members'>
  universityId: string
  point: { lat: number; lng: number } | null
  address: string
}

export type ListingFormErrors = Partial<Record<keyof ListingFormValues, string>>

export const EMPTY_LISTING: ListingFormValues = {
  title: '',
  categoryId: '',
  description: '',
  start: '',
  durationMinutes: '120',
  capacity: '8',
  difficulty: 'beginner',
  requirements: '',
  costType: 'free',
  costAmount: '',
  joinMode: 'approval_required',
  audience: 'everyone',
  universityId: '',
  point: null,
  address: '',
}

// İstanbul'da yaz saati yok: sabit UTC+3 (Requirements Spec, NFR notları).
const ISTANBUL_OFFSET_MS = 3 * 60 * 60 * 1000

/** Formun başlangıç değerini (İstanbul saati) ISO 8601'e çevirir: `…T09:00:00+03:00`. */
export function istanbulToIso(local: string): string {
  return `${local.length === 16 ? `${local}:00` : local}+03:00`
}

/** API'nin zamanını formun başlangıç değerine (İstanbul saati) çevirir. */
export function isoToIstanbul(iso: string): string {
  return new Date(new Date(iso).getTime() + ISTANBUL_OFFSET_MS).toISOString().slice(0, 16)
}

/** Formun en erken başlangıcı (`min`): şu an, İstanbul saatiyle. */
export function nowInIstanbul(now: Date = new Date()): string {
  return isoToIstanbul(now.toISOString())
}

/** `start` değerini tarih (`2026-12-10`) ve saat (`09:00`) parçalarına ayırır; parça boş olabilir. */
export function splitStart(start: string): { date: string; time: string } {
  const [date = '', time = ''] = start.split('T')
  return { date, time }
}

/** Tarih ve saat parçalarını `start` değerinde birleştirir; ikisi de boşsa `''`. */
export function joinStart(date: string, time: string): string {
  return date || time ? `${date}T${time}` : ''
}

function wholeNumber(value: string): number | null {
  return /^\d+$/.test(value.trim()) ? Number(value.trim()) : null
}

/** Sunucuya gitmeden yakalanabilen hatalar; mesajlar backend'inkilerle aynı anlamda. */
export function validateListing(values: ListingFormValues, now: Date = new Date()): ListingFormErrors {
  const errors: ListingFormErrors = {}
  const title = values.title.trim()
  if (title.length < TITLE_MIN || title.length > TITLE_MAX) {
    errors.title = `Title must be ${TITLE_MIN}–${TITLE_MAX} characters.`
  }
  if (!values.categoryId) errors.categoryId = 'Choose a category.'
  const description = values.description.trim()
  if (!description) errors.description = 'Describe the activity.'
  else if (description.length > DESCRIPTION_MAX) {
    errors.description = `Description must be at most ${DESCRIPTION_MAX} characters.`
  }
  const start = splitStart(values.start)
  if (!start.date && !start.time) errors.start = 'Choose the date and time.'
  else if (!start.date) errors.start = 'Choose the date.'
  else if (!start.time) errors.start = 'Choose the start time.'
  else if (new Date(istanbulToIso(values.start)).getTime() <= now.getTime()) {
    errors.start = 'The start time must be in the future.'
  }
  const duration = wholeNumber(values.durationMinutes)
  if (duration === null || duration < DURATION_MIN || duration > DURATION_MAX) {
    errors.durationMinutes = `Duration must be ${DURATION_MIN}–${DURATION_MAX} minutes.`
  }
  const capacity = wholeNumber(values.capacity)
  if (capacity === null || capacity < CAPACITY_MIN || capacity > CAPACITY_MAX) {
    errors.capacity = `Capacity must be ${CAPACITY_MIN}–${CAPACITY_MAX} people, including you.`
  }
  if (values.requirements.trim().length > REQUIREMENTS_MAX) {
    errors.requirements = `Requirements must be at most ${REQUIREMENTS_MAX} characters.`
  }
  if (values.costType === 'estimated') {
    const amount = Number(values.costAmount.replace(',', '.'))
    if (!values.costAmount.trim() || Number.isNaN(amount) || amount < 0) {
      errors.costAmount = 'Enter the estimated cost per person.'
    }
  }
  if (values.audience === 'one_university' && !values.universityId) {
    errors.universityId = 'Choose the university whose students can join.'
  }
  if (!values.point) errors.point = 'Pick the meeting point on the map.'
  const address = values.address.trim()
  if (!address) errors.address = 'Describe the meeting point.'
  else if (address.length > ADDRESS_MAX) {
    errors.address = `Meeting point must be at most ${ADDRESS_MAX} characters.`
  }
  return errors
}

/** `POST /listings` gövdesi. Değerler `validateListing`'den geçmiş olmalı. */
export function toCreateInput(values: ListingFormValues): ListingCreateInput {
  return {
    title: values.title.trim(),
    categoryId: values.categoryId,
    description: values.description.trim(),
    startTime: istanbulToIso(values.start),
    durationMinutes: Number(values.durationMinutes),
    location: { lat: values.point!.lat, lng: values.point!.lng, address: values.address.trim() },
    capacity: Number(values.capacity),
    difficulty: values.difficulty,
    requirements: values.requirements.trim() || null,
    cost:
      values.costType === 'free'
        ? { type: 'free' }
        : { type: 'estimated', amountPerPerson: Number(values.costAmount.replace(',', '.')) },
    joinMode: values.joinMode,
    audience: values.audience,
    restrictedUniversityId: values.audience === 'one_university' ? values.universityId : null,
  }
}

/** Düzenleme formunun başlangıç değerleri. Tam nokta organizatöre her zaman döner (FR-13). */
export function toFormValues(listing: ListingDetail): ListingFormValues {
  return {
    title: listing.title,
    categoryId: listing.category.id,
    description: listing.description,
    start: isoToIstanbul(listing.startTime),
    durationMinutes: String(listing.durationMinutes),
    capacity: String(listing.capacity),
    difficulty: listing.difficulty,
    requirements: listing.requirements ?? '',
    costType: listing.cost.type,
    costAmount: listing.cost.amountPerPerson === null ? '' : String(listing.cost.amountPerPerson),
    joinMode: listing.joinMode,
    audience: listing.audience === 'club_members' ? 'everyone' : listing.audience,
    universityId: listing.restrictedUniversity?.id ?? '',
    point: listing.exactLocation
      ? { lat: listing.exactLocation.lat, lng: listing.exactLocation.lng }
      : null,
    address: listing.exactLocation?.address ?? '',
  }
}

/**
 * Yalnızca değişen alanları içeren `PATCH /listings/{id}` gövdesi. Tarih, saat ya da yer
 * değişirse onaylı katılımcılara bildirim gider (FR-11); değişmeyen alanlar hiç gönderilmez.
 */
export function toUpdateInput(
  initial: ListingFormValues,
  values: ListingFormValues,
): ListingUpdateInput {
  const before = toCreateInput(initial)
  const after = toCreateInput(values)
  const patch: ListingUpdateInput = {}
  const keys: (keyof ListingCreateInput)[] = [
    'title',
    'categoryId',
    'description',
    'startTime',
    'durationMinutes',
    'capacity',
    'difficulty',
    'requirements',
    'joinMode',
  ]
  for (const key of keys) {
    if (before[key] !== after[key]) Object.assign(patch, { [key]: after[key] })
  }
  if (JSON.stringify(before.location) !== JSON.stringify(after.location)) {
    patch.location = after.location
  }
  if (JSON.stringify(before.cost) !== JSON.stringify(after.cost)) patch.cost = after.cost
  if (
    before.audience !== after.audience ||
    before.restrictedUniversityId !== after.restrictedUniversityId
  ) {
    patch.audience = after.audience
    patch.restrictedUniversityId = after.restrictedUniversityId
  }
  return patch
}

/** Alan hatalarını sunucunun alan adlarından (`location.address`) form alanlarına eşler. */
export function mapServerErrors(fields: Record<string, string>): ListingFormErrors {
  const map: Record<string, keyof ListingFormValues> = {
    title: 'title',
    categoryId: 'categoryId',
    description: 'description',
    startTime: 'start',
    durationMinutes: 'durationMinutes',
    capacity: 'capacity',
    difficulty: 'difficulty',
    requirements: 'requirements',
    cost: 'costAmount',
    'cost.amountPerPerson': 'costAmount',
    joinMode: 'joinMode',
    audience: 'audience',
    restrictedUniversityId: 'universityId',
    location: 'point',
    'location.lat': 'point',
    'location.lng': 'point',
    'location.address': 'address',
  }
  const errors: ListingFormErrors = {}
  for (const [field, message] of Object.entries(fields)) {
    const key = map[field]
    if (key && !(key in errors)) errors[key] = message
  }
  return errors
}

/** İlanın zamanı her zaman İstanbul saatiyle gösterilir. */
export function formatStart(iso: string): string {
  return new Date(iso).toLocaleString('en-GB', {
    timeZone: 'Europe/Istanbul',
    weekday: 'short',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function formatDuration(minutes: number): string {
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  if (hours === 0) return `${rest} min`
  return rest === 0 ? `${hours} h` : `${hours} h ${rest} min`
}
