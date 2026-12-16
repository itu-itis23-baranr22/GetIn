import type { Cost } from './api/types';

/** "Sat 28 Nov, 09:00" biçiminde yerel tarih ve saat. */
export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString('en-GB', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  });
}

/** 90 → "1 h 30 min". */
export function formatDuration(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  if (hours === 0) return `${rest} min`;
  return rest === 0 ? `${hours} h` : `${hours} h ${rest} min`;
}

export function formatCost(cost: Cost): string {
  if (cost.type === 'free' || cost.amountPerPerson === null) return 'Free';
  return `About ${cost.amountPerPerson} ${cost.currency ?? 'TRY'} per person`;
}
