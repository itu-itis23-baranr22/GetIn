import { Link } from 'react-router'
import { costLabel, DIFFICULTIES, formatStart, type ListingSummary } from '@/lib/discover'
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

/** Keşif listesindeki ilan kartı (US-16): yalnızca ilçe gösterilir, tam nokta yok (FR-13). */
export default function ListingCard({ listing, compact = false }: { listing: ListingSummary; compact?: boolean }) {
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
        {listing.waitlistOnly ? (
          <Pill tone="warn">Waitlist</Pill>
        ) : (
          <Pill tone="ok">
            {listing.placesLeft} {listing.placesLeft === 1 ? 'place' : 'places'} left
          </Pill>
        )}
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
          <span>
            by <span className="font-semibold">{organizer.displayName}</span> ·{' '}
            {trustLabel(organizer.trust)}
          </span>
          {organizer.verifiedStudent && (
            <Pill>Verified student · {organizer.verifiedStudent.universityName}</Pill>
          )}
          {organizer.trust.oftenCancels && <Pill tone="warn">Often cancels</Pill>}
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
