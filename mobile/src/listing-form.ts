import type { Audience, Difficulty, JoinMode, ListingDetail, ListingSummary } from './api/types';

/**
 * İlan formu (US-09, US-10): değerler, doğrulama ve API gövdeleri. Sınırlar backend'deki
 * app/schemas/listing.py ile aynı. Web karşılığı: web/src/lib/listing-form.ts.
 */

export const TITLE_MIN = 3;
export const TITLE_MAX = 100;
export const DESCRIPTION_MAX = 2000;
export const REQUIREMENTS_MAX = 500;
export const ADDRESS_MAX = 200;
export const DURATION_MIN = 15;
export const DURATION_MAX = 1440;
export const CAPACITY_MIN = 2;
export const CAPACITY_MAX = 100;
export const REASON_MAX = 300;
/** #171: başlangıca bundan az kala en az katılımcı sayısı konamaz ve değiştirilemez. */
export const MIN_PARTICIPANTS_LOCK_MS = 3 * 60 * 60 * 1000;

/**
 * #171: en az katılımcı göstergesi, ör. "6 / 11 needed"; sayıya ulaşıldıysa "Minimum reached".
 * Kural yoksa null. Sayı `participantCount`'tan gelir (`placesLeft`'ten türetilmez).
 */
export function minimumLabel(
  listing: Pick<ListingSummary, 'minParticipants' | 'participantCount'>,
): string | null {
  if (listing.minParticipants === null) return null;
  return listing.participantCount >= listing.minParticipants
    ? 'Minimum reached'
    : `${listing.participantCount} / ${listing.minParticipants} needed`;
}

export const JOIN_MODE_LABEL: Record<JoinMode, string> = {
  approval_required: 'I approve each request',
  open: 'Anyone can join right away',
};

export type FormAudience = Exclude<Audience, 'club_members'>;
export const AUDIENCE_LABEL: Record<FormAudience, string> = {
  everyone: 'Everyone',
  verified_students: 'Verified students only',
  one_university: 'Students of one university',
};

export type ListingFormValues = {
  title: string;
  categoryId: string;
  description: string;
  /** İstanbul günü: `2026-12-10`. */
  date: string;
  /** İstanbul saati: `09:00`. */
  time: string;
  durationMinutes: string;
  capacity: string;
  /** #171: en az katılımcı, organizatör dahil; `''` = kural yok. */
  minParticipants: string;
  difficulty: Difficulty;
  requirements: string;
  costType: 'free' | 'estimated';
  costAmount: string;
  joinMode: JoinMode;
  audience: FormAudience;
  universityId: string;
  point: { lat: number; lng: number } | null;
  address: string;
};

export type ListingFormErrors = Partial<Record<keyof ListingFormValues, string>>;

export const EMPTY_LISTING: ListingFormValues = {
  title: '', categoryId: '', description: '', date: '', time: '', durationMinutes: '120', capacity: '8',
  minParticipants: '', difficulty: 'beginner', requirements: '', costType: 'free', costAmount: '',
  joinMode: 'approval_required', audience: 'everyone', universityId: '', point: null, address: '',
};

// İstanbul'da yaz saati yok: sabit UTC+3.
const ISTANBUL_OFFSET_MS = 3 * 60 * 60 * 1000;
const DATE = /^\d{4}-\d{2}-\d{2}$/;
const TIME = /^([01]\d|2[0-3]):[0-5]\d$/;

/** Gün ve saatten (İstanbul) ISO 8601: `…T09:00:00+03:00`. */
export function toIso(date: string, time: string): string {
  return `${date}T${time}:00+03:00`;
}

/** API zamanını İstanbul günü ve saatine böler. */
export function fromIso(iso: string): { date: string; time: string } {
  const local = new Date(Date.parse(iso) + ISTANBUL_OFFSET_MS).toISOString();
  return { date: local.slice(0, 10), time: local.slice(11, 16) };
}

function wholeNumber(value: string): number | null {
  return /^\d+$/.test(value.trim()) ? Number(value.trim()) : null;
}

/** Formdaki en az katılımcı değeri; boşsa null. */
export function minParticipantsOf(values: ListingFormValues): number | null {
  return values.minParticipants.trim() === '' ? null : Number(values.minParticipants.trim());
}

/**
 * Düzenlemede en az katılımcı kuralları (#171; backend services/min_participants.check_update):
 * başlangıca 3 saatten az kala değiştirilemez, biri katıldıktan sonra yükseltilemez.
 */
export type MinParticipantsRules = {
  initial: number | null;
  initialStart: string;
  someoneJoined: boolean;
};

/** Düzenlemede alan kilitli mi: kayıtlı başlangıca 3 saatten az kaldı. */
export function minParticipantsLocked(rules: MinParticipantsRules, now: Date = new Date()): boolean {
  return Date.parse(rules.initialStart) - now.getTime() < MIN_PARTICIPANTS_LOCK_MS;
}

const MIN_TOO_LATE =
  'The minimum number of participants cannot be set or changed less than 3 hours before the start.';

/** Sunucuya gitmeden yakalanabilen hatalar; mesajlar backend'inkilerle aynı anlamda. */
export function validateListing(
  values: ListingFormValues,
  now: Date = new Date(),
  rules?: MinParticipantsRules,
): ListingFormErrors {
  const errors: ListingFormErrors = {};
  const title = values.title.trim();
  if (title.length < TITLE_MIN || title.length > TITLE_MAX) errors.title = `Title must be ${TITLE_MIN}–${TITLE_MAX} characters.`;
  if (!values.categoryId) errors.categoryId = 'Choose a category.';
  const description = values.description.trim();
  if (!description) errors.description = 'Describe the activity.';
  else if (description.length > DESCRIPTION_MAX) errors.description = `Description must be at most ${DESCRIPTION_MAX} characters.`;
  const validDate = DATE.test(values.date.trim()) && !Number.isNaN(Date.parse(values.date.trim()));
  if (!validDate) errors.date = 'Enter the date as YYYY-MM-DD.';
  if (!TIME.test(values.time.trim())) errors.time = 'Enter the time as HH:MM (24-hour).';
  if (validDate && !errors.time && Date.parse(toIso(values.date.trim(), values.time.trim())) <= now.getTime()) {
    errors.time = 'The start time must be in the future.';
  }
  const duration = wholeNumber(values.durationMinutes);
  if (duration === null || duration < DURATION_MIN || duration > DURATION_MAX) {
    errors.durationMinutes = `Duration must be ${DURATION_MIN}–${DURATION_MAX} minutes.`;
  }
  const capacity = wholeNumber(values.capacity);
  if (capacity === null || capacity < CAPACITY_MIN || capacity > CAPACITY_MAX) {
    errors.capacity = `Capacity must be ${CAPACITY_MIN}–${CAPACITY_MAX} people, including you.`;
  }
  const minimumText = values.minParticipants.trim();
  const hasValidStart = validDate && !errors.time;
  if (minimumText !== '') {
    const minimum = wholeNumber(minimumText);
    if (minimum === null || minimum < CAPACITY_MIN || minimum > CAPACITY_MAX) {
      errors.minParticipants = `Minimum must be ${CAPACITY_MIN}–${CAPACITY_MAX} people, including you.`;
    } else if (capacity !== null && !errors.capacity && minimum > capacity) {
      errors.minParticipants = 'The minimum number of participants cannot be higher than the capacity.';
    } else if (hasValidStart) {
      const startMs = Date.parse(toIso(values.date.trim(), values.time.trim()));
      if (!rules) {
        if (startMs - now.getTime() < MIN_PARTICIPANTS_LOCK_MS) errors.minParticipants = MIN_TOO_LATE;
      } else if (minimum !== rules.initial) {
        const earliest = Math.min(startMs, Date.parse(rules.initialStart));
        if (earliest - now.getTime() < MIN_PARTICIPANTS_LOCK_MS) {
          errors.minParticipants = MIN_TOO_LATE;
        } else if (rules.someoneJoined && minimum > (rules.initial ?? 0)) {
          errors.minParticipants =
            'The minimum number of participants cannot be raised after someone has joined. You can still lower it.';
        }
      }
    }
  } else if (rules && rules.initial !== null && hasValidStart) {
    const startMs = Date.parse(toIso(values.date.trim(), values.time.trim()));
    const earliest = Math.min(startMs, Date.parse(rules.initialStart));
    if (earliest - now.getTime() < MIN_PARTICIPANTS_LOCK_MS) errors.minParticipants = MIN_TOO_LATE;
  }
  if (values.requirements.trim().length > REQUIREMENTS_MAX) errors.requirements = `Requirements must be at most ${REQUIREMENTS_MAX} characters.`;
  if (values.costType === 'estimated') {
    const amount = Number(values.costAmount.replace(',', '.'));
    if (!values.costAmount.trim() || Number.isNaN(amount) || amount < 0) errors.costAmount = 'Enter the estimated cost per person.';
  }
  if (values.audience === 'one_university' && !values.universityId) errors.universityId = 'Choose the university whose students can join.';
  if (!values.point) errors.point = 'Choose the meeting point: use your location or long-press the map.';
  const address = values.address.trim();
  if (!address) errors.address = 'Describe the meeting point.';
  else if (address.length > ADDRESS_MAX) errors.address = `Meeting point must be at most ${ADDRESS_MAX} characters.`;
  return errors;
}

export type ListingInput = {
  title: string;
  categoryId: string;
  description: string;
  startTime: string;
  durationMinutes: number;
  location: { lat: number; lng: number; address: string };
  capacity: number;
  /** #171: organizatör dahil en az kişi (2 – capacity); null = kural yok. */
  minParticipants?: number | null;
  difficulty: Difficulty;
  requirements: string | null;
  cost: { type: 'free' } | { type: 'estimated'; amountPerPerson: number };
  joinMode: JoinMode;
  audience: FormAudience;
  restrictedUniversityId: string | null;
};

/** `POST /listings` gövdesi. Değerler `validateListing`'den geçmiş olmalı. */
export function toCreateInput(values: ListingFormValues): ListingInput {
  const minimum = minParticipantsOf(values);
  return {
    title: values.title.trim(),
    categoryId: values.categoryId,
    description: values.description.trim(),
    startTime: toIso(values.date.trim(), values.time.trim()),
    durationMinutes: Number(values.durationMinutes),
    location: { lat: values.point!.lat, lng: values.point!.lng, address: values.address.trim() },
    capacity: Number(values.capacity),
    ...(minimum !== null && { minParticipants: minimum }),
    difficulty: values.difficulty,
    requirements: values.requirements.trim() || null,
    cost: values.costType === 'free'
      ? { type: 'free' }
      : { type: 'estimated', amountPerPerson: Number(values.costAmount.replace(',', '.')) },
    joinMode: values.joinMode,
    audience: values.audience,
    restrictedUniversityId: values.audience === 'one_university' ? values.universityId : null,
  };
}

/** Düzenleme formunun başlangıç değerleri. Tam nokta organizatöre her zaman döner (FR-13). */
export function toFormValues(listing: ListingDetail): ListingFormValues {
  return {
    title: listing.title,
    categoryId: listing.category.id,
    description: listing.description,
    ...fromIso(listing.startTime),
    durationMinutes: String(listing.durationMinutes),
    capacity: String(listing.capacity),
    minParticipants: listing.minParticipants === null ? '' : String(listing.minParticipants),
    difficulty: listing.difficulty,
    requirements: listing.requirements ?? '',
    costType: listing.cost.type,
    costAmount: listing.cost.amountPerPerson === null ? '' : String(listing.cost.amountPerPerson),
    joinMode: listing.joinMode,
    audience: listing.audience === 'club_members' ? 'everyone' : listing.audience,
    universityId: listing.restrictedUniversity?.id ?? '',
    point: listing.exactLocation ? { lat: listing.exactLocation.lat, lng: listing.exactLocation.lng } : null,
    address: listing.exactLocation?.address ?? '',
  };
}

/**
 * Yalnızca değişen alanları içeren `PATCH /listings/{id}` gövdesi. Tarih, saat ya da yer değişirse
 * onaylı katılımcılara bildirim gider (FR-11).
 */
export function toUpdateInput(initial: ListingFormValues, values: ListingFormValues): Partial<ListingInput> {
  const before = toCreateInput(initial);
  const after = toCreateInput(values);
  const patch: Partial<ListingInput> = {};
  const keys = ['title', 'categoryId', 'description', 'startTime', 'durationMinutes', 'capacity', 'difficulty', 'requirements', 'joinMode'] as const;
  for (const key of keys) {
    if (before[key] !== after[key]) Object.assign(patch, { [key]: after[key] });
  }
  if (JSON.stringify(before.location) !== JSON.stringify(after.location)) patch.location = after.location;
  if (JSON.stringify(before.cost) !== JSON.stringify(after.cost)) patch.cost = after.cost;
  const minimum = minParticipantsOf(values);
  if (minParticipantsOf(initial) !== minimum) patch.minParticipants = minimum;
  if (before.audience !== after.audience || before.restrictedUniversityId !== after.restrictedUniversityId) {
    patch.audience = after.audience;
    patch.restrictedUniversityId = after.restrictedUniversityId;
  }
  return patch;
}

/** Sunucunun alan adlarını (`location.address`) form alanlarına eşler. */
export function mapServerErrors(fields: Record<string, string>): ListingFormErrors {
  const map: Record<string, keyof ListingFormValues> = {
    title: 'title', categoryId: 'categoryId', description: 'description', startTime: 'time',
    durationMinutes: 'durationMinutes', capacity: 'capacity', minParticipants: 'minParticipants',
    difficulty: 'difficulty', requirements: 'requirements',
    cost: 'costAmount', amountPerPerson: 'costAmount', joinMode: 'joinMode', audience: 'audience',
    restrictedUniversityId: 'universityId', location: 'point', lat: 'point', lng: 'point', address: 'address',
  };
  const errors: ListingFormErrors = {};
  for (const [field, message] of Object.entries(fields)) {
    const key = map[field];
    if (key && !(key in errors)) errors[key] = message;
  }
  return errors;
}
