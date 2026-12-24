import { Link } from 'react-router'
import { OftenCancelsBadge, StudentBadge } from '@/components/UserBadges'
import { costLabel, DIFFICULTIES, formatStart, type ListingSummary } from '@/lib/discover'
import { LISTING_STATUS_LABEL, minimumLabel } from '@/lib/listings-api'
import { trustLabel } from '@/lib/profile'
import { cn } from '@/lib/utils'

const DIFFICULTY_LABEL = Object.fromEntries(DIFFICULTIES.map((item) => [item.value, item.label]))

function Pill({ children, tone = 'muted' }: { children: React.ReactNode; tone?: 'muted' | 'warn' | 'ok' }) {
  return (
    <span
      className={cn(
        'rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap',
        tone === 'warn' && 'bg-primary/10 text-primary',
        tone === 'ok' && 'bg-secondary/10 text-secondary',
        tone === 'muted' && 'bg-muted text-muted-foreground',
      )}
    >
      {children}
    </span>
  )
}

/**
 * Keşif listesindeki ilan kartı (US-16): yalnızca ilçe gösterilir, tam nokta yok (FR-13).
 * `showStatus`: "My listings" sayfasında ilanın durumu da gösterilir (US-35).
 */
export default function ListingCard({
  listing,
  compact = false,
  showStatus = false,
}: {
  listing: ListingSummary
  compact?: boolean
  showStatus?: boolean
}) {
  const active = listing.status === 'open' || listing.status === 'full'
  const minimum = active ? minimumLabel(listing) : null
  const { organizer } = listing
  return (
    <article
      aria-label={listing.title}
      className="grid gap-2 rounded-card border bg-card p-4 text-card-foreground"
    >
      <div className="flex items-start justify-between gap-3">
        <Link to={`/listings/${listing.id}`} className="font-display text-lg font-bold hover:underline">
          {listing.title}
        </Link>
        <div className="flex flex-wrap justify-end gap-1.5">
          {showStatus && <Pill>{LISTING_STATUS_LABEL[listing.status]}</Pill>}
          {/* Kapanmış ilanda boş yer bilgisi anlamsız; keşifte yalnızca açık/dolu ilanlar gelir. */}
          {active &&
            (listing.waitlistOnly ? (
              <Pill tone="warn">Waitlist</Pill>
            ) : (
              <Pill tone="ok">
                {listing.placesLeft} {listing.placesLeft === 1 ? 'place' : 'places'} left
              </Pill>
            ))}
          {/* #171: en az katılımcı sayısı varsa. */}
          {minimum && <Pill tone={minimum === 'Minimum reached' ? 'ok' : 'warn'}>{minimum}</Pill>}
        </div>
      </div>
      <p className="text-sm text-muted-foreground">
        <time dateTime={listing.startTime}>{formatStart(listing.startTime)}</time> ·{' '}
        {listing.publicArea.district}
        {listing.distanceKm !== null && ` · ${listing.distanceKm} km away`}
      </p>
      <p className="text-sm text-muted-foreground">
        {listing.category.name} · {DIFFICULTY_LABEL[listing.difficulty]} · {costLabel(listing.cost)}
      </p>
      {!compact && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          {/* Kartta yer dar: rozetler yalnızca simge; yazılı hâli ilan detayında ve profilde. */}
          <span className="inline-flex flex-wrap items-center gap-1.5">
            <span>
              by <span className="font-semibold">{organizer.displayName}</span>
            </span>
            <StudentBadge student={organizer.verifiedStudent} iconOnly />
            <OftenCancelsBadge trust={organizer.trust} iconOnly />
            <span>· {trustLabel(organizer.trust)}</span>
          </span>
          {listing.club && (
            <Link to={`/clubs/${listing.club.id}`} className="hover:underline">
              <Pill tone="ok">{listing.club.name}</Pill>
            </Link>
          )}
          {listing.audience === 'club_members' && <Pill>Club members only</Pill>}
        </div>
      )}
    </article>
  )
}
