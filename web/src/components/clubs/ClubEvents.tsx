import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { Alert } from '@/components/ui/alert'
import { formatEventTime, getClubEvents, type ClubEvent } from '@/lib/club-api'
import { errorMessage } from '@/lib/problem'

type Load = { clubId: string; items: ClubEvent[] } | { clubId: string; error: string }

/** Kulübün yaklaşan resmi etkinlikleri (US-15-S3, US-34-S1, FR-17.1). */
export default function ClubEvents({ clubId }: { clubId: string }) {
  const [load, setLoad] = useState<Load | null>(null)

  useEffect(() => {
    let active = true
    getClubEvents(clubId)
      .then((page): Load => ({ clubId, items: page.items }))
      .catch((error: unknown): Load => ({ clubId, error: errorMessage(error) }))
      .then((next) => active && setLoad(next))
    return () => {
      active = false
    }
  }, [clubId])

  const current = load?.clubId === clubId ? load : null

  return (
    <section aria-labelledby="club-events" className="grid gap-3">
      <h2 id="club-events" className="font-display text-2xl font-bold">
        Upcoming events
      </h2>
      {!current && <p className="text-sm text-muted-foreground">Loading…</p>}
      {current && 'error' in current && <Alert>{current.error}</Alert>}
      {current && 'items' in current && current.items.length === 0 && (
        <p className="text-sm text-muted-foreground">No upcoming official events.</p>
      )}
      {current && 'items' in current && current.items.length > 0 && (
        <ul aria-label="Upcoming events" className="grid gap-2">
          {current.items.map((event) => (
            <li key={event.id} className="grid gap-1 rounded-xl border bg-card px-4 py-3 text-sm text-card-foreground">
              {/* İlan detayı rotası #105'te (listings/:listingId). */}
              <Link to={`/listings/${event.id}`} className="font-semibold hover:underline">
                {event.title}
              </Link>
              <span className="flex flex-wrap gap-x-2 text-muted-foreground">
                <time dateTime={event.startTime}>{formatEventTime(event.startTime)}</time>
                <span>· {event.publicArea.district}</span>
                <span>· {event.waitlistOnly ? 'Waitlist only' : `${event.placesLeft} places left`}</span>
                {event.audience === 'club_members' && (
                  <span className="font-semibold text-primary">· Club members only</span>
                )}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
