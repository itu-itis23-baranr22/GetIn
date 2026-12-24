import type {
  Audience,
  Difficulty,
  DraftField,
  JoinMode,
  ListingCreateInput,
  ListingDetail,
  ListingDraft,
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

export const AUDIENCE_LABEL: Record<Audience, string> = {
  everyone: 'Everyone',
  verified_students: 'Verified students only',
  one_university: 'Students of one university',
  // Backend kuralı (listing_service._resolve_audience): yalnızca resmi kulüp etkinliğinde (clubId).
  club_members: 'Members of this club',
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
  /** #171: en az katılımcı, organizatör dahil; `''` = kural yok. */
  minParticipants: string
  difficulty: Difficulty
  requirements: string
  costType: 'free' | 'estimated'
  costAmount: string
  joinMode: JoinMode
  /** `club_members` yalnızca `clubId` doluyken geçerlidir (FR-16). */
  audience: Audience
  universityId: string
  point: { lat: number; lng: number } | null
  address: string
  /** Resmi etkinlik için kulüp; `''` = kişisel ilan. Yalnızca oluştururken seçilir (FR-16). */
  clubId: string
}

export type ListingFormErrors = Partial<Record<keyof ListingFormValues, string>>

export const EMPTY_LISTING: ListingFormValues = {
  title: '',
  categoryId: '',
  description: '',
  start: '',
  durationMinutes: '120',
  capacity: '8',
  minParticipants: '',
  difficulty: 'beginner',
  requirements: '',
  costType: 'free',
  costAmount: '',
  joinMode: 'approval_required',
  audience: 'everyone',
  universityId: '',
  point: null,
  address: '',
  clubId: '',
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

function isDecimalNumber(value: string): boolean {
  const trimmed = value.trim().replace(',', '.')
  if (!trimmed) return false
  const parsed = Number(trimmed)
  return Number.isFinite(parsed) && !Number.isInteger(parsed)
}

/** #171: başlangıca bundan az kala en az katılımcı sayısı konamaz ve değiştirilemez. */
export const MIN_PARTICIPANTS_LOCK_MS = 3 * 60 * 60 * 1000

/** Formdaki en az katılımcı değeri; boşsa null. */
export function minParticipantsOf(values: ListingFormValues): number | null {
  return values.minParticipants.trim() === '' ? null : Number(values.minParticipants.trim())
}

/**
 * Düzenlemede en az katılımcı kuralları (#171; backend services/min_participants.check_update):
 * başlangıca 3 saatten az kala değiştirilemez, biri katıldıktan sonra yükseltilemez.
 */
export interface MinParticipantsRules {
  /** İlanın kayıtlı değeri. */
  initial: number | null
  /** İlanın kayıtlı başlangıcı (ISO). */
  initialStart: string
  /** Onaylı katılımcı var mı (sayılan kişi > 1, yalnız organizatör değil). */
  someoneJoined: boolean
}

/** Düzenlemede alan kilitli mi: kayıtlı başlangıca 3 saatten az kaldı. */
export function minParticipantsLocked(rules: MinParticipantsRules, now: Date = new Date()): boolean {
  return new Date(rules.initialStart).getTime() - now.getTime() < MIN_PARTICIPANTS_LOCK_MS
}

const MIN_TOO_LATE =
  'The minimum number of participants cannot be set or changed less than 3 hours before the start.'

/** Sunucuya gitmeden yakalanabilen hatalar; mesajlar backend'inkilerle aynı anlamda. */
export function validateListing(
  values: ListingFormValues,
  now: Date = new Date(),
  /** Yalnızca düzenlemede (#171). */
  rules?: MinParticipantsRules,
): ListingFormErrors {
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
  if (isDecimalNumber(values.durationMinutes)) {
    errors.durationMinutes = `Duration must be a whole number of minutes (${DURATION_MIN}–${DURATION_MAX}).`
  } else if (duration === null || duration < DURATION_MIN || duration > DURATION_MAX) {
    errors.durationMinutes = `Duration must be ${DURATION_MIN}–${DURATION_MAX} minutes.`
  }
  const capacity = wholeNumber(values.capacity)
  if (isDecimalNumber(values.capacity)) {
    errors.capacity = `Capacity must be a whole number of people (${CAPACITY_MIN}–${CAPACITY_MAX}, including you).`
  } else if (capacity === null || capacity < CAPACITY_MIN || capacity > CAPACITY_MAX) {
    errors.capacity = `Capacity must be ${CAPACITY_MIN}–${CAPACITY_MAX} people, including you.`
  }
  const minimumText = values.minParticipants.trim()
  if (minimumText !== '') {
    const minimum = wholeNumber(minimumText)
    if (isDecimalNumber(minimumText)) {
      errors.minParticipants = `Minimum must be a whole number of people (${CAPACITY_MIN}–${CAPACITY_MAX}, including you).`
    } else if (minimum === null || minimum < CAPACITY_MIN || minimum > CAPACITY_MAX) {
      errors.minParticipants = `Minimum must be ${CAPACITY_MIN}–${CAPACITY_MAX} people, including you.`
    } else if (capacity !== null && !errors.capacity && minimum > capacity) {
      errors.minParticipants = 'The minimum number of participants cannot be higher than the capacity.'
    } else if (!errors.start) {
      const startMs = new Date(istanbulToIso(values.start)).getTime()
      if (!rules) {
        if (startMs - now.getTime() < MIN_PARTICIPANTS_LOCK_MS) errors.minParticipants = MIN_TOO_LATE
      } else if (minimum !== rules.initial) {
        // Backend gibi: eski ya da yeni başlangıçtan hangisi yakınsa ona bakılır.
        const earliest = Math.min(startMs, new Date(rules.initialStart).getTime())
        if (earliest - now.getTime() < MIN_PARTICIPANTS_LOCK_MS) {
          errors.minParticipants = MIN_TOO_LATE
        } else if (rules.someoneJoined && minimum > (rules.initial ?? 0)) {
          errors.minParticipants =
            'The minimum number of participants cannot be raised after someone has joined. You can still lower it.'
        }
      }
    }
  } else if (rules && rules.initial !== null && !errors.start) {
    // Kuralı kaldırmak da değiştirmektir: başlangıca 3 saatten az kala yapılamaz.
    const earliest = Math.min(
      new Date(istanbulToIso(values.start)).getTime(),
      new Date(rules.initialStart).getTime(),
    )
    if (earliest - now.getTime() < MIN_PARTICIPANTS_LOCK_MS) errors.minParticipants = MIN_TOO_LATE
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
    // Kişisel ilanda alan hiç gönderilmez.
    ...(values.clubId && { clubId: values.clubId }),
    // #171: boşsa gönderilmez (kural yok).
    ...(minParticipantsOf(values) !== null && { minParticipants: minParticipantsOf(values) }),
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
    minParticipants: listing.minParticipants === null ? '' : String(listing.minParticipants),
    difficulty: listing.difficulty,
    requirements: listing.requirements ?? '',
    costType: listing.cost.type,
    costAmount: listing.cost.amountPerPerson === null ? '' : String(listing.cost.amountPerPerson),
    joinMode: listing.joinMode,
    // club_members korunur: eskiden 'everyone'a çevrilip formda yanlış gösteriliyordu.
    audience: listing.audience,
    universityId: listing.restrictedUniversity?.id ?? '',
    point: listing.exactLocation
      ? { lat: listing.exactLocation.lat, lng: listing.exactLocation.lng }
      : null,
    address: listing.exactLocation?.address ?? '',
    clubId: listing.club?.id ?? '',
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
  // #171: boşaltılırsa null gönderilir, kural kalkar.
  const minimum = minParticipantsOf(values)
  if (minParticipantsOf(initial) !== minimum) patch.minParticipants = minimum
  if (
    before.audience !== after.audience ||
    before.restrictedUniversityId !== after.restrictedUniversityId
  ) {
    patch.audience = after.audience
    patch.restrictedUniversityId = after.restrictedUniversityId
  }
  return patch
}

// ───────── açıklamadan doldurma (US-27, FR-41) ─────────

/**
 * Taslaktaki dolu alanları mevcut form değerlerinin üzerine yazar; null alanlara dokunmaz.
 * Nokta (`point`) hiç değişmez: taslakta koordinat yoktur, yer adı yalnızca açıklama alanına yazılır.
 */
export function draftToFormValues(
  draft: ListingDraft,
  current: ListingFormValues,
): ListingFormValues {
  const next: ListingFormValues = { ...current }
  if (draft.title !== null) next.title = draft.title
  if (draft.categoryId !== null) next.categoryId = draft.categoryId
  if (draft.description !== null) next.description = draft.description
  if (draft.startTime !== null) {
    next.start = isoToIstanbul(draft.startTime)
  } else if (draft.startDate !== null || draft.startTimeOfDay !== null) {
    // Yalnızca tarih (ör. "Saturday morning") ya da yalnızca saat belli: diğer parça olduğu gibi kalır.
    const before = splitStart(current.start)
    next.start = joinStart(draft.startDate ?? before.date, draft.startTimeOfDay ?? before.time)
  }
  if (draft.durationMinutes !== null) next.durationMinutes = String(draft.durationMinutes)
  if (draft.capacity !== null) next.capacity = String(draft.capacity)
  if (draft.difficulty !== null) next.difficulty = draft.difficulty
  if (draft.cost !== null) {
    next.costType = draft.cost.type
    if (draft.cost.type === 'free') next.costAmount = ''
    else if (draft.cost.amountPerPerson !== null) {
      next.costAmount = String(draft.cost.amountPerPerson)
    }
  }
  if (draft.locationQuery !== null) next.address = draft.locationQuery
  return next
}

/** Taslağın doldurduğu form alanlarının sayısı (tarih ve saat tek alan sayılır). */
export function draftFilledCount(draft: ListingDraft): number {
  return [
    draft.title,
    draft.categoryId,
    draft.description,
    draft.startDate ?? draft.startTimeOfDay,
    draft.durationMinutes,
    draft.capacity,
    draft.difficulty,
    draft.cost,
    draft.locationQuery,
  ].filter((value) => value !== null).length
}

export type ListingFormNotes = Partial<Record<keyof ListingFormValues, string>>

const NOT_FOUND = 'Not found in your description. Fill it in.'
const NOT_FOUND_DEFAULT = 'Not found in your description. Check this value.'

/** Doldurulamayan alan → formdaki alan ve uyarısı. Tarih ve yer aşağıda ayrıca ele alınır. */
const UNFILLED_NOTE: Partial<Record<DraftField, [keyof ListingFormValues, string]>> = {
  title: ['title', NOT_FOUND],
  categoryId: ['categoryId', NOT_FOUND],
  description: ['description', NOT_FOUND],
  durationMinutes: ['durationMinutes', NOT_FOUND_DEFAULT],
  capacity: ['capacity', NOT_FOUND_DEFAULT],
  difficulty: ['difficulty', NOT_FOUND_DEFAULT],
  cost: ['costType', NOT_FOUND_DEFAULT],
}

/**
 * Doldurmadan sonra formda vurgulanacak alanlar ve uyarıları: doldurulamayanlar, yarım kalan
 * başlangıç ve her zaman haritadan seçilmesi gereken nokta.
 */
export function draftNotes(draft: ListingDraft): ListingFormNotes {
  const notes: ListingFormNotes = {}
  for (const field of draft.unfilledFields) {
    const entry = UNFILLED_NOTE[field]
    if (entry) notes[entry[0]] = entry[1]
  }
  if (draft.startTime === null) {
    if (draft.startDate !== null && draft.startTimeOfDay === null) {
      notes.start = 'Your description gives the date but not the time. Choose the start time.'
    } else if (draft.startDate === null && draft.startTimeOfDay !== null) {
      notes.start = 'Your description gives the time but not the date. Choose the date.'
    } else if (draft.startDate !== null && draft.startTimeOfDay !== null) {
      notes.start = 'This date and time has already passed. Choose a new one.'
    } else {
      notes.start = 'Not found in your description. Choose the date and time.'
    }
  }
  if (draft.locationQuery === null) notes.address = NOT_FOUND
  notes.point = 'Pick the exact point on the map.'
  return notes
}

/** Kullanıcının elle değiştirdiği ve doldurmanın başka bir değerle değiştireceği alanlar. */
export function overwrittenFields(
  current: ListingFormValues,
  next: ListingFormValues,
): (keyof ListingFormValues)[] {
  return (Object.keys(current) as (keyof ListingFormValues)[]).filter((key) => {
    if (key === 'start') {
      // Tarih ve saat ayrı bakılır: yalnızca boş parçayı dolduran taslak üzerine yazmaz.
      const before = splitStart(current.start)
      const after = splitStart(next.start)
      return (
        (before.date !== '' && before.date !== after.date) ||
        (before.time !== '' && before.time !== after.time)
      )
    }
    return (
      JSON.stringify(current[key]) !== JSON.stringify(EMPTY_LISTING[key]) &&
      JSON.stringify(current[key]) !== JSON.stringify(next[key])
    )
  })
}

/** Onay mesajlarında kullanılan alan adları (formdaki etiketlerle aynı). */
export const FIELD_LABEL: Record<keyof ListingFormValues, string> = {
  title: 'Title',
  categoryId: 'Category',
  description: 'Description',
  start: 'Date and time',
  durationMinutes: 'Duration',
  capacity: 'Capacity',
  minParticipants: 'Minimum participants',
  difficulty: 'Difficulty',
  requirements: 'Requirements',
  costType: 'Cost',
  costAmount: 'Cost',
  joinMode: 'Joining',
  audience: 'Who can join',
  universityId: 'University',
  point: 'Meeting point',
  address: 'Meeting point description',
  clubId: 'Post as official club event',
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
    minParticipants: 'minParticipants',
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
    clubId: 'clubId',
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
