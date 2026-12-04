import { useEffect, useId, useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import StarRating from '@/components/StarRating'
import TrustBadge from '@/components/TrustBadge'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { formatStart } from '@/lib/listing-form'
import type { ListingDetail, UserSummary } from '@/lib/listings-api'
import { errorMessage, toProblem } from '@/lib/problem'
import {
  DISPUTE_MAX,
  DISPUTE_MIN,
  disputeNoShow,
  getMyRatingTasks,
  rateAttendee,
  ratingClosesAt,
  ratingOpensAt,
  type RatingTasks,
} from '@/lib/ratings-api'

type Phase =
  | { kind: 'loading' }
  | { kind: 'hidden' }
  | { kind: 'not-yet'; opensAt: string; closesAt: string }
  | { kind: 'open'; tasks: RatingTasks }
  | { kind: 'closed'; closesAt: string }
  | { kind: 'no-show'; deadline: string; expired: boolean }
  | { kind: 'error'; message: string }

const PANEL = 'grid gap-4 rounded-card border bg-card p-6 text-card-foreground'
const TEXTAREA_CLASS =
  'w-full rounded-xl border bg-card px-4 py-3 text-sm text-card-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring'

function RateRow({
  listingId,
  person,
  rated,
  onRated,
}: {
  listingId: string
  person: UserSummary
  rated: boolean
  onRated: () => void
}) {
  const [stars, setStars] = useState<number | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit() {
    if (stars === null) return
    setSubmitting(true)
    setError(null)
    try {
      await rateAttendee(listingId, person.id, stars)
      onRated()
    } catch (caught) {
      // Başka bir sekmeden zaten puanlanmışsa sonuç aynı: puan verildi.
      if (toProblem(caught)?.code === 'ALREADY_RATED') onRated()
      else setError(errorMessage(caught))
      setSubmitting(false)
    }
  }

  return (
    <li className="grid gap-2 border-b pb-4 last:border-b-0 last:pb-0">
      <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
        <span className="grid gap-0.5">
          <Link
            to={`/users/${person.id}`}
            className="font-medium underline-offset-4 hover:underline"
          >
            {person.displayName}
          </Link>
          <span className="text-xs text-muted-foreground">
            <TrustBadge trust={person.trust} />
          </span>
        </span>
        {rated ? (
          <span className="font-medium text-secondary">✓ Rated</span>
        ) : (
          <span className="flex items-center gap-3">
            <StarRating
              label={`Rate ${person.displayName}`}
              value={stars}
              onChange={setStars}
              disabled={submitting}
            />
            <Button
              type="button"
              size="sm"
              onClick={submit}
              disabled={stars === null || submitting}
              aria-label={`Send rating for ${person.displayName}`}
            >
              {submitting ? 'Sending…' : 'Send'}
            </Button>
          </span>
        )}
      </div>
      {error && <p className="text-xs text-primary">{error}</p>}
    </li>
  )
}

function DisputeForm({ listingId, deadline }: { listingId: string; deadline: string }) {
  const fieldId = useId()
  const [explanation, setExplanation] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [done, setDone] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const text = explanation.trim()
    if (text.length < DISPUTE_MIN) {
      setError(`Explain what happened in at least ${DISPUTE_MIN} characters.`)
      return
    }
    setSubmitting(true)
    setError(null)
    try {
      await disputeNoShow(listingId, text)
      setDone('Your dispute was sent to the moderators. You will be notified of the decision.')
    } catch (caught) {
      setSubmitting(false)
      if (toProblem(caught)?.code === 'DISPUTE_ALREADY_EXISTS') {
        setDone('You have already disputed this marking. You will be notified of the decision.')
      } else {
        setError(fieldErrorOf(caught) ?? errorMessage(caught))
      }
    }
  }

  if (done) return <p className="text-sm font-medium text-secondary">{done}</p>
  return (
    <form onSubmit={handleSubmit} noValidate className="grid gap-3">
      <p className="text-sm">
        If this is a mistake, tell the moderators what happened by {formatStart(deadline)}. If
        they accept it, the no-show is removed from your trust score.
      </p>
      {error && <Alert>{error}</Alert>}
      <label htmlFor={fieldId} className="text-sm font-medium">
        What happened?
      </label>
      <textarea
        id={fieldId}
        rows={3}
        maxLength={DISPUTE_MAX}
        value={explanation}
        onChange={(event) => setExplanation(event.target.value)}
        className={TEXTAREA_CLASS}
      />
      <p className="text-xs text-muted-foreground">
        {explanation.trim().length} / {DISPUTE_MAX} characters.
      </p>
      <div>
        <Button type="submit" disabled={submitting}>
          {submitting ? 'Sending…' : 'Send dispute'}
        </Button>
      </div>
    </form>
  )
}

function fieldErrorOf(error: unknown): string | null {
  return toProblem(error)?.errors[0]?.message ?? null
}

/**
 * Etkinlikten sonra diğer katılımcıları puanlama (US-24; FR-34). Pencere yoklama kesinleşince
 * (bitişten 24 saat sonra) açılır ve 48 saat sürer. Gelmedi işaretlenen katılımcı puanlayamaz;
 * onun yerine işaretlemeye itiraz edebilir (US-45; FR-57).
 */
export default function RatingPanel({ listing }: { listing: ListingDetail }) {
  const headingId = useId()
  const [phase, setPhase] = useState<Phase>({ kind: 'loading' })
  const [rated, setRated] = useState<Set<string>>(new Set())
  const isParticipant = listing.viewer.role === 'participant'

  useEffect(() => {
    let active = true
    getMyRatingTasks(listing.id)
      .then((tasks): Phase => {
        if (tasks.windowClosesAt === null) return { kind: 'hidden' } // Etkinlik gerçekleşmedi.
        if (tasks.windowOpen) return { kind: 'open', tasks }
        // Pencere kapalı: yoklama kesinleşmeden liste boş döner; kesinleştiyse pencere bitmiştir.
        const closed =
          tasks.attendees.length > 0 || Date.now() >= new Date(tasks.windowClosesAt).getTime()
        return closed
          ? { kind: 'closed', closesAt: tasks.windowClosesAt }
          : {
              kind: 'not-yet',
              opensAt: ratingOpensAt(listing).toISOString(),
              closesAt: tasks.windowClosesAt,
            }
      })
      .catch((error: unknown): Phase => {
        // Onaylı katılımcı ama yoklama kesinleşince katılımcı değil: gelmedi işaretlenmiş.
        if (toProblem(error)?.code === 'NOT_AN_ATTENDEE' && isParticipant) {
          const deadline = ratingClosesAt(listing)
          return {
            kind: 'no-show',
            deadline: deadline.toISOString(),
            expired: Date.now() >= deadline.getTime(),
          }
        }
        return { kind: 'error', message: errorMessage(error) }
      })
      .then((next) => {
        if (!active) return
        setPhase(next)
        if (next.kind === 'open') {
          setRated(
            new Set(next.tasks.attendees.filter((a) => a.ratedByMe).map((a) => a.user.id)),
          )
        }
      })
    return () => {
      active = false
    }
  }, [listing, isParticipant])

  if (phase.kind === 'loading' || phase.kind === 'hidden') return null

  if (phase.kind === 'no-show') {
    return (
      <section aria-labelledby={headingId} className={PANEL}>
        <h2 id={headingId} className="font-display text-2xl font-bold tracking-tight">
          You were marked as a no-show
        </h2>
        <p className="text-sm text-muted-foreground">
          The organizer marked you as not attending. You cannot rate the others, and the no-show
          lowers your trust score.
        </p>
        {phase.expired ? (
          <p className="text-sm">The time to dispute it ended on {formatStart(phase.deadline)}.</p>
        ) : (
          <DisputeForm listingId={listing.id} deadline={phase.deadline} />
        )}
      </section>
    )
  }

  return (
    <section aria-labelledby={headingId} className={PANEL}>
      <h2 id={headingId} className="font-display text-2xl font-bold tracking-tight">
        Rate the other attendees
      </h2>
      {phase.kind === 'error' && <Alert>{phase.message}</Alert>}
      {phase.kind === 'not-yet' && (
        <p className="text-sm text-muted-foreground">
          Once attendance is final you can rate the others, from {formatStart(phase.opensAt)}{' '}
          until {formatStart(phase.closesAt)}.
        </p>
      )}
      {phase.kind === 'closed' && (
        <p className="text-sm text-muted-foreground">
          The rating window closed on {formatStart(phase.closesAt)}.
        </p>
      )}
      {phase.kind === 'open' && (
        <>
          <p className="text-sm text-muted-foreground">
            Give each person 1 to 5 stars, once, until{' '}
            {formatStart(phase.tasks.windowClosesAt!)}. Nobody sees individual ratings; they count
            towards trust scores after the window closes.
          </p>
          {phase.tasks.attendees.length === 0 ? (
            <p className="text-sm">Nobody else attended this activity.</p>
          ) : (
            <ul className="grid gap-4">
              {phase.tasks.attendees.map(({ user }) => (
                <RateRow
                  key={user.id}
                  listingId={listing.id}
                  person={user}
                  rated={rated.has(user.id)}
                  onRated={() => setRated((current) => new Set(current).add(user.id))}
                />
              ))}
            </ul>
          )}
        </>
      )}
    </section>
  )
}
