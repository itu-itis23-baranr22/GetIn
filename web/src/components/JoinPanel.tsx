import { useEffect, useId, useState, type FormEvent } from 'react'
import { Link, useLocation } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { formatStart } from '@/lib/listing-form'
import type { ListingDetail } from '@/lib/listings-api'
import {
  acceptOffer,
  declineOffer,
  getMyJoinRequests,
  MESSAGE_MAX,
  sendJoinRequest,
  withdrawJoinRequest,
  type JoinRequest,
} from '@/lib/participation-api'
import { joinResultMessage } from '@/lib/participation'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'

const DAY_MS = 24 * 60 * 60 * 1000

function Panel({ children }: { children: React.ReactNode }) {
  return (
    <div
      role="region"
      aria-label="Participation"
      className="grid gap-3 rounded-card border bg-card p-5 text-card-foreground"
    >
      {children}
    </div>
  )
}

/**
 * İlan detayında katılımcı tarafı (US-18, US-20, US-21): istek gönderme, durum, geri çekme,
 * ayrılma ve bekleme listesi teklifine cevap. Her işlemden sonra ilan yeniden yüklenir (`onChanged`): onaylanan
 * kullanıcı tam buluşma noktasını ancak yeni yanıtla görür (FR-13).
 */
export default function JoinPanel({
  listing,
  onChanged,
}: {
  listing: ListingDetail
  /**
   * İşlem bitince çağrılır; sayfa ilanı yeniden yükler. İşlem sürerken oturum değiştiyse sayfa bu
   * çağrıyı yok sayar (panel o arada kaldırılmış olabilir, bu yüzden kontrol sayfadadır).
   */
  onChanged: (message: string) => void
}) {
  const { status } = useAuth()
  const location = useLocation()
  const messageId = useId()
  const [message, setMessage] = useState('')
  const [fieldError, setFieldError] = useState<string | undefined>()
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [confirmingLeave, setConfirmingLeave] = useState(false)
  // Ayrılma onayı açıldığı anda hesaplanır (render saf kalsın).
  const [startsWithinADay, setStartsWithinADay] = useState(false)
  // Bekleme listesi sırası ve teklif süresi ilan yanıtında yok; kendi isteklerimden bulunur.
  const [details, setDetails] = useState<{ key: string; request: JoinRequest | null } | null>(null)

  const { joinRequestId, joinRequestStatus } = listing.viewer
  const needsDetails =
    joinRequestId !== null && (joinRequestStatus === 'waitlisted' || joinRequestStatus === 'offered')
  const detailsKey = `${joinRequestId}|${joinRequestStatus}|${listing.updatedAt}`

  useEffect(() => {
    if (!needsDetails) return
    let active = true
    getMyJoinRequests({ statuses: [joinRequestStatus!], upcomingOnly: false, pageSize: 100 })
      .then((page) => page.items.find((item) => item.id === joinRequestId) ?? null)
      .catch(() => null) // Ayrıntı alınamazsa yalnızca durum gösterilir.
      .then((request) => active && setDetails({ key: detailsKey, request }))
    return () => {
      active = false
    }
  }, [needsDetails, joinRequestId, joinRequestStatus, detailsKey])

  const request = details?.key === detailsKey ? details.request : null

  /** İşlemi çalıştırır; sürerken düğmeler kilitlidir, sonunda ilan yeniden yüklenir. */
  async function run(action: () => Promise<string>) {
    if (busy) return
    setBusy(true)
    setError(null)
    setFieldError(undefined)
    try {
      const text = await action()
      setConfirmingLeave(false)
      onChanged(text)
    } catch (caught) {
      const problem = toProblem(caught)
      const fields = fieldErrorMap(problem)
      if (fields.message) setFieldError(fields.message)
      else if (problem?.code === 'ALREADY_REQUESTED' || problem?.code === 'INVALID_REQUEST_STATE') {
        // Durum bu arada değişmiş (ör. başka sekmede): mevcut durum gösterilsin (US-18-S2).
        onChanged(problem.detail ?? errorMessage(caught))
      } else setError(errorMessage(caught))
    } finally {
      setBusy(false)
    }
  }

  if (status !== 'authenticated') {
    return (
      <Panel>
        <p className="text-sm">Sign in to join this activity.</p>
        <Button asChild className="justify-self-start">
          <Link to="/login" state={{ from: location.pathname + location.search }}>
            Sign in to join
          </Link>
        </Button>
      </Panel>
    )
  }

  const joinable = listing.status === 'open' || listing.status === 'full'
  const errorBox = error && <Alert>{error}</Alert>

  if (joinRequestStatus === 'approved') {
    return (
      <Panel>
        {errorBox}
        <p className="text-sm font-semibold">✓ You are going to this activity.</p>
        {joinable &&
          (confirmingLeave ? (
            <div className="grid gap-3">
              <p className="text-sm">
                Leave this activity? Your place will be offered to the next person on the waitlist.
                {startsWithinADay &&
                  ' It starts in less than 24 hours: leaving now counts as a last-minute cancellation and lowers your trust score.'}
              </p>
              <div className="flex flex-wrap gap-3">
                <Button
                  disabled={busy}
                  onClick={() =>
                    run(async () => {
                      const result = await withdrawJoinRequest(joinRequestId!)
                      return result.lastMinuteCancellation
                        ? 'You left the activity. This was recorded as a last-minute cancellation.'
                        : 'You left the activity.'
                    })
                  }
                >
                  {busy ? 'Leaving…' : 'Yes, leave'}
                </Button>
                <Button variant="ghost" disabled={busy} onClick={() => setConfirmingLeave(false)}>
                  Stay
                </Button>
              </div>
            </div>
          ) : (
            <Button
              variant="outline"
              className="justify-self-start"
              onClick={() => {
                setStartsWithinADay(new Date(listing.startTime).getTime() - Date.now() < DAY_MS)
                setConfirmingLeave(true)
              }}
            >
              Leave activity
            </Button>
          ))}
      </Panel>
    )
  }

  if (joinRequestStatus === 'pending' || joinRequestStatus === 'waitlisted') {
    const waitlisted = joinRequestStatus === 'waitlisted'
    return (
      <Panel>
        {errorBox}
        <p className="text-sm font-semibold">
          {waitlisted
            ? request?.waitlistPosition
              ? `You are #${request.waitlistPosition} on the waitlist.`
              : 'You are on the waitlist.'
            : 'Your request is waiting for the organizer’s decision.'}
        </p>
        {waitlisted && (
          <p className="text-xs text-muted-foreground">
            If a place becomes free you will get an offer and have to confirm it.
          </p>
        )}
        <Button
          variant="outline"
          className="justify-self-start"
          disabled={busy}
          onClick={() =>
            run(async () => {
              await withdrawJoinRequest(joinRequestId!)
              return waitlisted ? 'You left the waitlist.' : 'Your request was withdrawn.'
            })
          }
        >
          {busy ? 'Withdrawing…' : waitlisted ? 'Leave the waitlist' : 'Withdraw request'}
        </Button>
      </Panel>
    )
  }

  if (joinRequestStatus === 'offered') {
    return (
      <Panel>
        {errorBox}
        <p className="text-sm font-semibold">A place is free for you.</p>
        <p className="text-sm">
          {request?.offer
            ? `Confirm before ${formatStart(request.offer.expiresAt)}, otherwise the place goes to the next person.`
            : 'Confirm soon, otherwise the place goes to the next person.'}
        </p>
        <div className="flex flex-wrap gap-3">
          <Button
            disabled={busy}
            onClick={() =>
              run(async () => {
                await acceptOffer(joinRequestId!)
                return "You're in! The exact meeting point is now shown below."
              })
            }
          >
            I'm joining
          </Button>
          <Button
            variant="outline"
            disabled={busy}
            onClick={() =>
              run(async () => {
                await declineOffer(joinRequestId!)
                return 'You declined the place. No cancellation is recorded.'
              })
            }
          >
            I can't come
          </Button>
        </div>
      </Panel>
    )
  }

  if (joinRequestStatus === 'rejected' || joinRequestStatus === 'removed') {
    const text =
      joinRequestStatus === 'rejected'
        ? 'The organizer declined your request for this activity.'
        : listing.viewer.removalReason
          ? 'You were removed from this activity after repeated flagged messages.'
          : 'The organizer removed you from this activity.'
    return (
      <Panel>
        <p className="text-sm">{text}</p>
      </Panel>
    )
  }

  // İstek yok, ya da geri çekilmiş / süresi dolmuş: yeniden istenebilir.
  if (!joinable) return null

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (message.trim().length > MESSAGE_MAX) {
      setFieldError(`Message must be at most ${MESSAGE_MAX} characters.`)
      return
    }
    await run(async () => joinResultMessage(await sendJoinRequest(listing.id, message.trim() || null)))
  }

  const action = listing.waitlistOnly
    ? 'Join the waitlist'
    : listing.joinMode === 'open'
      ? 'Join'
      : 'Request to join'

  return (
    <Panel>
      <form onSubmit={handleSubmit} noValidate className="grid gap-3">
        {errorBox}
        {joinRequestStatus === 'expired' && (
          <p className="text-sm text-muted-foreground">Your earlier request or offer expired.</p>
        )}
        <p className="text-sm">
          {listing.waitlistOnly
            ? 'This activity is full. You can join the waitlist.'
            : listing.joinMode === 'open'
              ? 'You join right away while there are free places.'
              : 'The organizer approves each request.'}
        </p>
        <label htmlFor={messageId} className="text-sm font-medium">
          Message to the organizer (optional)
        </label>
        <textarea
          id={messageId}
          rows={2}
          value={message}
          onChange={(event) => setMessage(event.target.value)}
          aria-invalid={fieldError ? true : undefined}
          className="w-full rounded-xl border bg-card px-4 py-3 text-sm text-card-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring aria-invalid:border-primary"
        />
        <p className="text-xs text-muted-foreground">
          {message.trim().length} / {MESSAGE_MAX} characters.
        </p>
        {fieldError && <p className="text-xs text-primary">{fieldError}</p>}
        <Button type="submit" className="justify-self-start" disabled={busy}>
          {busy ? 'Sending…' : action}
        </Button>
      </form>
    </Panel>
  )
}
