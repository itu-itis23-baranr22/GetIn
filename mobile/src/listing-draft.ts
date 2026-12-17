import type { Difficulty } from './api/types';
import type { ListingFormValues } from './listing-form';

/**
 * Açıklamadan form doldurma (US-27, #50). `POST /listings/parse-description` hiçbir şey kaydetmez;
 * dönen taslak forma yazılır, organizatör kontrol edip yayımlar. Şema: backend
 * app/schemas/listing.py `ListingDraft`.
 */

export const PARSE_TEXT_MIN = 10;
export const PARSE_TEXT_MAX = 1000;

export type DraftField =
  | 'title' | 'categoryId' | 'description' | 'startDate' | 'startTimeOfDay' | 'startTime'
  | 'durationMinutes' | 'locationQuery' | 'capacity' | 'difficulty' | 'cost';

export type ListingDraft = {
  title: string | null;
  categoryId: string | null;
  description: string | null;
  /** İstanbul günü: `2026-12-12`. */
  startDate: string | null;
  /** İstanbul saati: `09:00`. */
  startTimeOfDay: string | null;
  startTime: string | null;
  durationMinutes: number | null;
  /** Haritada aranacak yer adı; koordinat yok, nokta elle seçilir. */
  locationQuery: string | null;
  capacity: number | null;
  difficulty: Difficulty | null;
  cost: { type: 'free' | 'estimated'; amountPerPerson: number | null; currency: string | null } | null;
  unfilledFields: DraftField[];
};

const FIELD_LABEL: Partial<Record<DraftField, string>> = {
  title: 'title',
  categoryId: 'category',
  description: 'description',
  startDate: 'date',
  startTimeOfDay: 'start time',
  durationMinutes: 'duration',
  locationQuery: 'meeting point',
  capacity: 'capacity',
  difficulty: 'difficulty',
  cost: 'cost',
};

/**
 * Taslaktaki dolu değerleri forma yazar; boş gelenler formda olduğu gibi kalır. Yer adı buluşma
 * noktası açıklamasına yazılır (boşsa); haritadaki iğneyi organizatör yine kendisi koyar.
 */
export function applyDraft(values: ListingFormValues, draft: ListingDraft): Partial<ListingFormValues> {
  const patch: Partial<ListingFormValues> = {};
  if (draft.title) patch.title = draft.title;
  if (draft.categoryId) patch.categoryId = draft.categoryId;
  if (draft.description) patch.description = draft.description;
  if (draft.startDate) patch.date = draft.startDate;
  if (draft.startTimeOfDay) patch.time = draft.startTimeOfDay;
  if (draft.durationMinutes !== null) patch.durationMinutes = String(draft.durationMinutes);
  if (draft.capacity !== null) patch.capacity = String(draft.capacity);
  if (draft.difficulty) patch.difficulty = draft.difficulty;
  if (draft.cost) {
    patch.costType = draft.cost.type;
    patch.costAmount = draft.cost.type === 'estimated' && draft.cost.amountPerPerson !== null ? String(draft.cost.amountPerPerson) : '';
  }
  if (draft.locationQuery && !values.address.trim()) patch.address = draft.locationQuery;
  return patch;
}

/** Organizatörün kendisinin doldurması gereken alanlar, okunur biçimde ("date, start time"). */
export function unfilledSummary(draft: ListingDraft): string | null {
  const labels = draft.unfilledFields
    .map((field) => FIELD_LABEL[field])
    .filter((label): label is string => Boolean(label));
  // Tarih ve saat dolu ama başlangıç geçmişte kaldığı için `startTime` reddedildiyse kullanıcıyı uyar.
  if (
    draft.unfilledFields.includes('startTime')
    && draft.startDate !== null
    && draft.startTimeOfDay !== null
    && !draft.unfilledFields.includes('startDate')
    && !draft.unfilledFields.includes('startTimeOfDay')
  ) {
    labels.push('future start time');
  }
  const unique = [...new Set(labels)];
  return unique.length > 0 ? unique.join(', ') : null;
}
