import type { ListingSummary } from './api/types';

/**
 * En az katılımcı durumu (#171): "6 / 11 needed" ya da sayı tamamlandıysa "11 joined, minimum reached".
 * Sınır yoksa ya da ilan artık katılıma açık değilse null.
 */
export function minimumStatus(listing: ListingSummary): { text: string; reached: boolean } | null {
  const minimum = listing.minParticipants;
  if (!minimum || (listing.status !== 'open' && listing.status !== 'full')) return null;
  // Sunucu sayıyı göndermezse boş yerlerden hesaplanır; bekleyen bir teklif varsa bir fazla çıkabilir.
  const joined = listing.participantCount ?? listing.capacity - listing.placesLeft;
  const reached = joined >= minimum;
  return { reached, text: reached ? `${joined} joined, minimum reached` : `${joined} / ${minimum} needed` };
}
