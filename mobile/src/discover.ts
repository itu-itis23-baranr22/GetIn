import type { Difficulty } from './api/types';

/**
 * Keşif filtreleri (US-16, US-17, US-35; FR-18 – FR-21) ve `GET /listings` sorgusu.
 * Web karşılığı: web/src/lib/discover.ts.
 */

export type DateRange = 'any' | 'today' | 'week' | 'month';
export type View = 'list' | 'map';
export type Point = { lat: number; lng: number };

export type DiscoverFilters = {
  q: string;
  categories: string[];
  range: DateRange;
  difficulty: Difficulty | null;
  freeOnly: boolean;
  maxCost: string;
  radiusKm: number | null;
};

export const EMPTY_FILTERS: DiscoverFilters = {
  q: '', categories: [], range: 'any', difficulty: null, freeOnly: false, maxCost: '', radiusKm: null,
};

export const DIFFICULTIES: { value: Difficulty; label: string }[] = [
  { value: 'beginner', label: 'Beginner' },
  { value: 'intermediate', label: 'Intermediate' },
  { value: 'advanced', label: 'Advanced' },
];

export const RANGES: { value: DateRange; label: string }[] = [
  { value: 'any', label: 'Any time' },
  { value: 'today', label: 'Today' },
  { value: 'week', label: 'Next 7 days' },
  { value: 'month', label: 'Next 30 days' },
];

export const DISTANCES_KM = [5, 10, 15, 25, 50];

/** Listede 20, haritada 100 ilan istenir (backend sınırı 100). */
export const PAGE_SIZE: Record<View, number> = { list: 20, map: 100 };

export function hasFilters(filters: DiscoverFilters): boolean {
  return Boolean(
    filters.q.trim() || filters.categories.length || filters.range !== 'any' || filters.difficulty
      || filters.freeOnly || filters.maxCost.trim() || filters.radiusKm !== null,
  );
}

/** Tarih aralığının üst sınırı (gün sonu); `now` testte sabitlenebilsin diye parametre. */
function rangeEnd(range: DateRange, now: Date): Date | null {
  if (range === 'any') return null;
  const end = new Date(now);
  if (range === 'week') end.setDate(end.getDate() + 7);
  else if (range === 'month') end.setDate(end.getDate() + 30);
  end.setHours(23, 59, 59, 0);
  return end;
}

/** Filtrelerden `GET /listings` sorgusu. Nokta varsa mesafeler gelir; yarıçap yalnızca seçilince süzer. */
export function searchQuery(
  filters: DiscoverFilters,
  options: { point: Point | null; view: View; page: number; now?: Date },
): string {
  const query = new URLSearchParams();
  if (filters.q.trim()) query.set('q', filters.q.trim());
  for (const id of filters.categories) query.append('category', id);
  const end = rangeEnd(filters.range, options.now ?? new Date());
  if (end) query.set('to', end.toISOString());
  if (filters.difficulty) query.append('difficulty', filters.difficulty);
  if (filters.freeOnly) query.set('freeOnly', 'true');
  if (filters.maxCost.trim()) query.set('maxCost', filters.maxCost.trim());
  if (options.point) {
    query.set('lat', options.point.lat.toFixed(5));
    query.set('lng', options.point.lng.toFixed(5));
    if (filters.radiusKm !== null) query.set('radiusKm', String(filters.radiusKm));
  }
  query.set('page', String(options.view === 'map' ? 1 : options.page));
  query.set('pageSize', String(PAGE_SIZE[options.view]));
  return query.toString();
}
