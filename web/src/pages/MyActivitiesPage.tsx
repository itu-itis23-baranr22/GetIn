import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import PageLoader from '@/components/PageLoader'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { formatStart } from '@/lib/listing-form'
import {
  activityLabels,
  filterActivities,
  loadMyActivities,
  type Activity,
  type ActivityFilter,
  type MyActivities,
} from '@/lib/my-activities'
import { errorMessage } from '@/lib/problem'

const FILTERS: { value: ActivityFilter; label: string }[] = [
  { value: 'all', label: 'All' },
  { value: 'joined', label: 'Joined' },
  { value: 'organized', label: 'Organized' },
]

function readFilter(value: string | null): ActivityFilter {
  return value === 'joined' || value === 'organized' ? value : 'all'
}

type Result =
  | { key: string; kind: 'ok'; data: MyActivities }
  | { key: string; kind: 'error'; message: string }

/** Etiketin yanındaki kısa ek bilgi (bekleme sırası, teklif süresi, organizatör için durum). */
function detail(activity: Activity): string | null {
  if (activity.role === 'organizer') {
    if (activity.listingStatus === 'under_review') return 'Under review'
    if (activity.listingStatus === 'full') return 'Full'
    if (activity.listingStatus === 'started') return 'Started'
    return null
  }
  if (activity.listingStatus === 'started') return 'Started'
  if (activity.requestStatus === 'waitlisted' && activity.waitlistPosition) {
    return `#${activity.waitlistPosition} on the waitlist`
  }
  if (activity.requestStatus === 'offered' && activity.offerExpiresAt) {
    return `Confirm before ${formatStart(activity.offerExpiresAt)}`
  }
  return null
}

const EMPTY: Record<'upcoming' | 'past', Record<ActivityFilter, string>> = {
  upcoming: {
    all: 'No upcoming activities. Activities you organize, join or request to join will appear here.',
    joined: 'You have not joined or requested to join any upcoming activities.',
    organized: 'You are not organizing any upcoming activities.',
  },
  past: {
    all: 'No past activities yet.',
    joined: 'No past activities you joined.',
    organized: 'No past activities you organized.',
  },
}

function ActivityItem({ activity }: { activity: Activity }) {
  const extra = detail(activity)
  return (
    <li>
      <article
        aria-label={activity.title}
        className="grid gap-1 rounded-card border bg-card p-4 text-card-foreground"
      >
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <Link
            to={`/listings/${activity.id}`}
            className="font-semibold underline-offset-4 hover:underline"
          >
            {activity.title}
          </Link>
          <span className="flex flex-wrap gap-x-1.5 text-xs font-bold tracking-[0.12em] text-primary uppercase">
            {activityLabels(activity).map((label, index) => (
              <span key={label} className="flex gap-x-1.5">
                {index > 0 && <span aria-hidden="true">·</span>}
                <span>{label}</span>
              </span>
            ))}
          </span>
        </div>
        <p className="text-sm text-muted-foreground">
          {formatStart(activity.startTime)}
          {extra && ` · ${extra}`}
        </p>
        {activity.requestStatus === 'offered' && activity.listingStatus !== 'cancelled' && (
          <p className="text-sm">
            <Link to="/my-requests" className="font-medium underline underline-offset-4">
              Respond to the offer
            </Link>
          </p>
        )}
      </article>
    </li>
  )
}

function Section({
  title,
  items,
  empty,
  hint,
}: {
  title: string
  items: Activity[]
  empty: string
  hint?: string
}) {
  const id = `my-activities-${title.toLowerCase()}`
  return (
    <section aria-labelledby={id} className="grid gap-3">
      <h2 id={id} className="font-display text-2xl font-semibold">
        {title}
      </h2>
      {hint && items.length > 0 && <p className="text-sm text-muted-foreground">{hint}</p>}
      {items.length === 0 ? (
        <p className="text-muted-foreground">{empty}</p>
      ) : (
        <ul className="grid gap-3">
          {items.map((activity) => (
            <ActivityItem key={activity.id} activity={activity} />
          ))}
        </ul>
      )}
    </section>
  )
}

/** Katıldığım ve düzenlediğim etkinlikler, yaklaşan ve geçmiş (#166). */
export default function MyActivitiesPage() {
  const { user } = useAuth()
  const [params, setParams] = useSearchParams()
  const filter = readFilter(params.get('filter'))
  const [reloadToken, setReloadToken] = useState(0)
  const [result, setResult] = useState<Result | null>(null)

  // Filtre istemcide uygulanır; veri yalnızca hesap değişince ya da "Try again" ile yeniden çekilir.
  const key = `${user?.id ?? ''}|${reloadToken}`

  useEffect(() => {
    const controller = new AbortController()
    loadMyActivities(controller.signal)
      .then((data): Result => ({ key, kind: 'ok', data }))
      .catch((caught: unknown): Result => ({ key, kind: 'error', message: errorMessage(caught) }))
      .then((next) => {
        if (!controller.signal.aborted) setResult(next)
      })
    return () => controller.abort()
  }, [key])

  function changeFilter(next: ActivityFilter) {
    setParams(next === 'all' ? {} : { filter: next }, { replace: true })
  }

  const current = result?.key === key ? result : null

  return (
    <section className="mx-auto grid w-full max-w-2xl gap-6 py-12 md:py-20">
      <div className="grid gap-2">
        <h1 className="font-display text-4xl font-bold tracking-tight">My activities</h1>
        <p className="text-muted-foreground">
          Everything you organize or join, upcoming and past.
        </p>
        {/* PO kararı (#166): iki sayfa menüden kalktı, buradan açılır. Teklif yanıtlama, istek geri
            çekme ve etkinlikten ayrılma /my-requests'te kalır. */}
        <ul aria-label="Related pages" className="grid gap-1 text-sm">
          <li>
            <Link to="/my-requests" className="font-medium underline underline-offset-4">
              My requests
            </Link>{' '}
            <span className="text-muted-foreground">
              · Respond to offers, withdraw a request or leave an activity.
            </span>
          </li>
          <li>
            <Link to="/my-listings" className="font-medium underline underline-offset-4">
              My listings
            </Link>{' '}
            <span className="text-muted-foreground">· Edit or cancel the listings you created.</span>
          </li>
        </ul>
      </div>

      <div role="group" aria-label="Filter" className="flex flex-wrap gap-2">
        {FILTERS.map(({ value, label }) => (
          <Button
            key={value}
            size="sm"
            variant={filter === value ? 'default' : 'outline'}
            aria-pressed={filter === value}
            onClick={() => changeFilter(value)}
          >
            {label}
          </Button>
        ))}
      </div>

      {!current ? (
        <PageLoader />
      ) : current.kind === 'error' ? (
        <div className="grid justify-items-start gap-3">
          <Alert>{current.message}</Alert>
          <Button variant="outline" size="sm" onClick={() => setReloadToken((n) => n + 1)}>
            Try again
          </Button>
        </div>
      ) : (
        (() => {
          const cancelledItems = filterActivities(current.data.cancelled, filter)
          return (
            <>
              <Section
                title="Upcoming"
                items={filterActivities(current.data.upcoming, filter)}
                empty={EMPTY.upcoming[filter]}
              />
              <Section
                title="Past"
                items={filterActivities(current.data.past, filter)}
                empty={EMPTY.past[filter]}
                hint="Open a finished activity to mark attendance or rate the other attendees."
              />
              {cancelledItems.length > 0 && (
                <Section title="Cancelled" items={cancelledItems} empty="" />
              )}
              {current.data.upcoming.length === 0 &&
                current.data.past.length === 0 &&
                current.data.cancelled.length === 0 && (
                  <p className="text-sm">
                    <Link to="/" className="font-medium underline underline-offset-4">
                      Find an activity
                    </Link>{' '}
                    or{' '}
                    <Link to="/listings/new" className="font-medium underline underline-offset-4">
                      create a listing
                    </Link>
                    .
                  </p>
                )}
            </>
          )
        })()
      )}
    </section>
  )
}
