import type { Trust } from '@/lib/listings-api'
import { trustLabel } from '@/lib/profile'

/**
 * Güven puanı ve uyarı rozeti (US-25, US-42; FR-35, FR-54). En az 3 puan sayılana kadar
 * "New member" görünür; tek tek puanlar hiç gösterilmez.
 */
export default function TrustBadge({ trust }: { trust: Trust }) {
  const scored = !trust.isNewMember && trust.score !== null
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <span>{trustLabel(trust)}</span>
      {scored && (
        <span className="text-xs text-muted-foreground">
          ({trust.ratingCount} {trust.ratingCount === 1 ? 'rating' : 'ratings'})
        </span>
      )}
      {trust.oftenCancels && (
        <span
          title="Cancelled at the last minute or missed activities several times in the last 90 days."
          className="rounded-full border border-primary/50 bg-primary/10 px-3 py-0.5 text-xs font-semibold"
        >
          Often cancels
        </span>
      )}
    </span>
  )
}
