import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { formatStart } from '@/lib/listing-form'
import type { ListingDetail, UserSummary } from '@/lib/listings-api'
import {
  approveJoinRequest,
  getListingJoinRequests,
  getParticipants,
  rejectJoinRequest,
  removeParticipant,
  type JoinRequest,
  type Participant,
} from '@/lib/participation-api'
import { errorMessage, toProblem } from '@/lib/problem'

type Data =
  | { listing: ListingDetail; kind: 'ok'; requests: JoinRequest[]; participants: Participant[] }
  | { listing: ListingDetail; kind: 'error'; message: string }

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="grid gap-2">
      <h2 className="text-xs font-bold tracking-[0.12em] text-muted-foreground uppercase">{title}</h2>
      {children}
    </section>
  )
}

/** Profil bağlantılı ad; sık iptal edenlerde uyarı rozetiyle (FR-54.1, US-42). */
function Person({ user }: { user: UserSummary }) {
  return (
    <>
      <Link to={`/users/${user.id}`} className="font-medium underline-offset-4 hover:underline">
        {user.displayName}
      </Link>
      {user.trust.oftenCancels && (
        <span className="rounded-full border border-primary/50 bg-primary/10 px-3 py-0.5 text-xs font-semibold">
          Often cancels
        </span>
      )}
    </>
  )
}

/**
 * Organizatörün ilan detayındaki paneli (US-19): bekleyen istekleri onaylar/reddeder, bekleme
 * listesini görür, katılımcı çıkarır. Her işlemden sonra ilan (ve bu panel) yeniden yüklenir.
 */
export default function OrganizerPanel({
  listing,
  onChanged,
}: {
  listing: ListingDetail
  onChanged: (message: string) => void
}) {
  const [data, setData] = useState<Data | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [confirmRemove, setConfirmRemove] = useState<string | null>(null)

  // İlan her yeniden yüklendiğinde (yeni nesne) istekler ve katılımcılar da yeniden istenir.
  useEffect(() => {
    let active = true
    Promise.all([
      getListingJoinRequests(listing.id, {
        statuses: ['pending', 'waitlisted', 'offered'],
        pageSize: 100,
      }),
      getParticipants(listing.id),
    ])
      .then(([page, people]): Data => ({
        listing,
        kind: 'ok',
        requests: page.items,
        participants: people.items,
      }))
      .catch((caught: unknown): Data => ({ listing, kind: 'error', message: errorMessage(caught) }))
      .then((next) => active && setData(next))
    return () => {
      active = false
    }
  }, [listing])

  async function run(action: () => Promise<string>) {
    if (busy) return
    setBusy(true)
    setError(null)
    try {
      const text = await action()
      setConfirmRemove(null)
      onChanged(text)
    } catch (caught) {
      const problem = toProblem(caught)
      if (problem?.code === 'LISTING_FULL' || problem?.code === 'INVALID_REQUEST_STATE') {
        // US-19-S3: son yer bu arada dolduysa backend isteği bekleme listesine aldı; güncel hâli göster.
        onChanged(problem.detail ?? errorMessage(caught))
      } else {
        setError(errorMessage(caught))
      }
    } finally {
      setBusy(false)
    }
  }

  const current = data?.listing === listing ? data : null
  const editable = listing.status === 'open' || listing.status === 'full'

  return (
    <div
      role="region"
      aria-label="Participants and requests"
      className="grid gap-5 rounded-card border bg-card p-5 text-card-foreground"
    >
      {error && <Alert>{error}</Alert>}
      {!current ? (
        <p role="status" className="text-sm text-muted-foreground">
          Loading requests…
        </p>
      ) : current.kind === 'error' ? (
        <Alert>{current.message}</Alert>
      ) : (
        <>
          <Section title="Join requests">
            {current.requests.filter((r) => r.status === 'pending').length === 0 ? (
              <p className="text-sm text-muted-foreground">No pending requests.</p>
            ) : (
              <ul className="grid gap-3">
                {current.requests
                  .filter((r) => r.status === 'pending')
                  .map((request) => (
                    <li key={request.id} className="grid gap-2 border-b pb-3 last:border-b-0">
                      <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
                        <Person user={request.applicant} />
                        <span className="text-xs text-muted-foreground">
                          · {formatStart(request.createdAt)}
                        </span>
                      </span>
                      {request.message && (
                        <p className="text-sm text-muted-foreground">“{request.message}”</p>
                      )}
                      {editable && (
                        <div className="flex flex-wrap gap-2">
                          <Button
                            size="sm"
                            disabled={busy}
                            aria-label={`Approve ${request.applicant.displayName}`}
                            onClick={() =>
                              run(async () => {
                                await approveJoinRequest(request.id)
                                return `${request.applicant.displayName} is approved.`
                              })
                            }
                          >
                            Approve
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={busy}
                            aria-label={`Decline ${request.applicant.displayName}`}
                            onClick={() =>
                              run(async () => {
                                await rejectJoinRequest(request.id)
                                return `${request.applicant.displayName}'s request was declined.`
                              })
                            }
                          >
                            Decline
                          </Button>
                        </div>
                      )}
                    </li>
                  ))}
              </ul>
            )}
          </Section>

          {current.requests.some((r) => r.status !== 'pending') && (
            <Section title="Waitlist">
              <ol className="grid gap-2">
                {current.requests
                  .filter((r) => r.status !== 'pending')
                  .map((request) => (
                    <li key={request.id} className="flex flex-wrap items-center gap-2 text-sm">
                      {request.waitlistPosition && (
                        <span className="text-muted-foreground">#{request.waitlistPosition}</span>
                      )}
                      <Person user={request.applicant} />
                      {request.status === 'offered' && request.offer && (
                        <span className="text-xs text-muted-foreground">
                          · place offered until {formatStart(request.offer.expiresAt)}
                        </span>
                      )}
                      {editable && request.status === 'waitlisted' && (
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={busy}
                          aria-label={`Decline ${request.applicant.displayName}`}
                          onClick={() =>
                            run(async () => {
                              await rejectJoinRequest(request.id)
                              return `${request.applicant.displayName} was removed from the waitlist.`
                            })
                          }
                        >
                          Decline
                        </Button>
                      )}
                    </li>
                  ))}
              </ol>
            </Section>
          )}

          <Section title={`Participants (${current.participants.length} of ${listing.capacity})`}>
            {current.participants.length === 0 ? (
              <p className="text-sm text-muted-foreground">Nobody has joined yet.</p>
            ) : (
              <ul className="grid gap-2">
                {current.participants.map((participant) => (
                  <li key={participant.joinRequestId} className="grid gap-2 text-sm">
                    <span className="flex flex-wrap items-center gap-2">
                      <Person user={participant.user} />
                      {participant.promotedFromWaitlist && (
                        <span className="text-xs text-muted-foreground">· from the waitlist</span>
                      )}
                      {editable && confirmRemove !== participant.joinRequestId && (
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={busy}
                          aria-label={`Remove ${participant.user.displayName}`}
                          onClick={() => setConfirmRemove(participant.joinRequestId)}
                        >
                          Remove
                        </Button>
                      )}
                    </span>
                    {confirmRemove === participant.joinRequestId && (
                      <span className="flex flex-wrap items-center gap-2">
                        <span>
                          Remove {participant.user.displayName}? They will be notified and their place
                          goes to the waitlist.
                        </span>
                        <Button
                          size="sm"
                          disabled={busy}
                          onClick={() =>
                            run(async () => {
                              await removeParticipant(participant.joinRequestId)
                              return `${participant.user.displayName} was removed.`
                            })
                          }
                        >
                          Yes, remove
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={busy}
                          onClick={() => setConfirmRemove(null)}
                        >
                          Keep
                        </Button>
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Section>
        </>
      )}
    </div>
  )
}
