import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import PageLoader from '@/components/PageLoader'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { formatStart } from '@/lib/listing-form'
import { requestStatusLabel } from '@/lib/participation'
import {
  acceptOffer,
  declineOffer,
  getMyJoinRequests,
  withdrawJoinRequest,
  type JoinRequest,
  type JoinRequestPage,
} from '@/lib/participation-api'
import { errorMessage, toProblem } from '@/lib/problem'

const PAGE_SIZE = 20
const DAY_MS = 24 * 60 * 60 * 1000

type Result =
  | { key: string; kind: 'ok'; page: JoinRequestPage }
  | { key: string; kind: 'error'; message: string }

function detail(request: JoinRequest): string | null {
  if (request.status === 'waitlisted' && request.waitlistPosition) {
    return `#${request.waitlistPosition} on the waitlist`
  }
  if (request.status === 'offered' && request.offer) {
    return `Confirm before ${formatStart(request.offer.expiresAt)}`
  }
  if (request.status === 'removed' && request.removalReason) {
    return 'Removed after repeated flagged messages.'
  }
  return null
}

/** Kullanıcının istekleri ve katılımları (US-18, US-20, US-21); en yakın etkinlik önce. */
export default function MyRequestsPage() {
  const { user } = useAuth()
  const [upcomingOnly, setUpcomingOnly] = useState(true)
  const [pageNumber, setPageNumber] = useState(1)
  const [reloadToken, setReloadToken] = useState(0)
  const [result, setResult] = useState<Result | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  // Ayrılma onayı: hangi istek için açık, etkinliğe 24 saatten az mı var (açılınca hesaplanır).
  const [confirmLeave, setConfirmLeave] = useState<{ id: string; soon: boolean } | null>(null)

  const key = `${user?.id ?? ''}|${upcomingOnly}|${pageNumber}`
  const latestKey = useRef(key)
  useEffect(() => {
    latestKey.current = key
  }, [key])

  useEffect(() => {
    let active = true
    getMyJoinRequests({ upcomingOnly, page: pageNumber, pageSize: PAGE_SIZE })
      .then((page): Result => ({ key, kind: 'ok', page }))
      .catch((caught: unknown): Result => ({ key, kind: 'error', message: errorMessage(caught) }))
      .then((next) => active && setResult(next))
    return () => {
      active = false
    }
  }, [key, upcomingOnly, pageNumber, reloadToken])

  /** İşlemi çalıştırır; sürerken tüm düğmeler kilitli, sonunda liste yeniden yüklenir. */
  async function run(action: () => Promise<string>) {
    if (busy) return
    const startedFor = key
    setBusy(true)
    setActionError(null)
    setMessage(null)
    try {
      const text = await action()
      if (latestKey.current !== startedFor) return // Bu arada filtre, sayfa ya da hesap değişti.
      setConfirmLeave(null)
      setMessage(text)
      setReloadToken((current) => current + 1)
    } catch (caught) {
      if (latestKey.current !== startedFor) return
      const problem = toProblem(caught)
      if (problem?.code === 'INVALID_REQUEST_STATE' || problem?.code === 'OFFER_EXPIRED') {
        // Durum bu arada değişmiş (ör. teklif süresi doldu): güncel listeyi göster.
        setActionError(problem.detail ?? errorMessage(caught))
        setReloadToken((current) => current + 1)
      } else {
        setActionError(errorMessage(caught))
      }
    } finally {
      setBusy(false)
    }
  }

  function changeFilter(next: boolean) {
    setUpcomingOnly(next)
    setPageNumber(1)
    setMessage(null)
    setActionError(null)
    setConfirmLeave(null)
  }

  const current = result?.key === key ? result : null

  return (
    <section className="mx-auto grid w-full max-w-2xl gap-6 py-12 md:py-20">
      <div className="grid gap-2">
        <h1 className="font-display text-4xl font-bold tracking-tight">My requests</h1>
        <p className="text-muted-foreground">
          Activities you asked to join, and the ones you are going to.
        </p>
      </div>

      <div role="group" aria-label="Filter" className="flex flex-wrap gap-2">
        <Button
          size="sm"
          variant={upcomingOnly ? 'default' : 'outline'}
          aria-pressed={upcomingOnly}
          onClick={() => changeFilter(true)}
        >
          Upcoming
        </Button>
        <Button
          size="sm"
          variant={upcomingOnly ? 'outline' : 'default'}
          aria-pressed={!upcomingOnly}
          onClick={() => changeFilter(false)}
        >
          All
        </Button>
      </div>

      {message && <Alert>{message}</Alert>}
      {actionError && <Alert>{actionError}</Alert>}

      {!current ? (
        <PageLoader />
      ) : current.kind === 'error' ? (
        <Alert>{current.message}</Alert>
      ) : current.page.items.length === 0 ? (
        <p className="text-muted-foreground">
          {upcomingOnly ? 'You have no upcoming requests.' : 'You have not sent any requests yet.'}{' '}
          <Link to="/" className="font-medium text-foreground underline underline-offset-4">
            Find an activity
          </Link>
        </p>
      ) : (
        <>
          <ul className="grid gap-3">
            {current.page.items.map((request) => {
              const extra = detail(request)
              const open = request.listing.status === 'open' || request.listing.status === 'full'
              return (
                <li
                  key={request.id}
                  className="grid gap-2 rounded-card border bg-card p-4 text-card-foreground"
                >
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <Link
                      to={`/listings/${request.listing.id}`}
                      className="font-semibold underline-offset-4 hover:underline"
                    >
                      {request.listing.title}
                    </Link>
                    <span className="text-xs font-bold tracking-[0.12em] text-primary uppercase">
                      {requestStatusLabel(request)}
                    </span>
                  </div>
                  <p className="text-sm text-muted-foreground">
                    {formatStart(request.listing.startTime)}
                    {extra && ` · ${extra}`}
                  </p>

                  {open && request.status === 'offered' && (
                    <div className="flex flex-wrap gap-2">
                      <Button
                        size="sm"
                        disabled={busy}
                        onClick={() =>
                          run(async () => {
                            await acceptOffer(request.id)
                            return `You're in! See the exact meeting point on “${request.listing.title}”.`
                          })
                        }
                      >
                        I'm joining
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={busy}
                        onClick={() =>
                          run(async () => {
                            await declineOffer(request.id)
                            return 'You declined the place. No cancellation is recorded.'
                          })
                        }
                      >
                        I can't come
                      </Button>
                    </div>
                  )}

                  {open && (request.status === 'pending' || request.status === 'waitlisted') && (
                    <Button
                      size="sm"
                      variant="outline"
                      className="justify-self-start"
                      disabled={busy}
                      onClick={() =>
                        run(async () => {
                          await withdrawJoinRequest(request.id)
                          return request.status === 'waitlisted'
                            ? 'You left the waitlist.'
                            : 'Your request was withdrawn.'
                        })
                      }
                    >
                      {request.status === 'waitlisted' ? 'Leave the waitlist' : 'Withdraw request'}
                    </Button>
                  )}

                  {open && request.status === 'approved' &&
                    (confirmLeave?.id === request.id ? (
                      <div className="grid gap-2">
                        <p className="text-sm">
                          Leave “{request.listing.title}”? Your place will be offered to the next
                          person on the waitlist.
                          {confirmLeave.soon &&
                            ' It starts in less than 24 hours: leaving now counts as a last-minute cancellation and lowers your trust score.'}
                        </p>
                        <div className="flex flex-wrap gap-2">
                          <Button
                            size="sm"
                            disabled={busy}
                            onClick={() =>
                              run(async () => {
                                const left = await withdrawJoinRequest(request.id)
                                return left.lastMinuteCancellation
                                  ? 'You left the activity. This was recorded as a last-minute cancellation.'
                                  : 'You left the activity.'
                              })
                            }
                          >
                            Yes, leave
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            disabled={busy}
                            onClick={() => setConfirmLeave(null)}
                          >
                            Stay
                          </Button>
                        </div>
                      </div>
                    ) : (
                      <Button
                        size="sm"
                        variant="outline"
                        className="justify-self-start"
                        disabled={busy}
                        aria-label={`Leave ${request.listing.title}`}
                        onClick={() =>
                          setConfirmLeave({
                            id: request.id,
                            soon: new Date(request.listing.startTime).getTime() - Date.now() < DAY_MS,
                          })
                        }
                      >
                        Leave activity
                      </Button>
                    ))}
                </li>
              )
            })}
          </ul>

          {current.page.totalItems > PAGE_SIZE && (
            <nav aria-label="Pages" className="flex items-center gap-3 text-sm">
              <Button
                size="sm"
                variant="outline"
                disabled={pageNumber === 1}
                onClick={() => setPageNumber((n) => n - 1)}
              >
                Previous
              </Button>
              <span>
                Page {pageNumber} of {Math.ceil(current.page.totalItems / PAGE_SIZE)}
              </span>
              <Button
                size="sm"
                variant="outline"
                disabled={pageNumber * PAGE_SIZE >= current.page.totalItems}
                onClick={() => setPageNumber((n) => n + 1)}
              >
                Next
              </Button>
            </nav>
          )}
        </>
      )}
    </section>
  )
}
