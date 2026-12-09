import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { decideMembership, getMembershipRequests, type MembershipRequest } from '@/lib/club-api'
import { errorMessage } from '@/lib/problem'
import { formatDate } from '@/lib/profile'

interface PendingRequestsProps {
  clubId: string
  /** Üst bileşen her değişiklikte artırır; liste yeniden yüklenir. */
  version: number
  onChanged: (message: string) => void
}

/** Kulüp yöneticisi için bekleyen üyelik istekleri (US-14-S1, FR-15.1). En eski önce. */
export default function PendingRequests({ clubId, version, onChanged }: PendingRequestsProps) {
  const [items, setItems] = useState<MembershipRequest[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    getMembershipRequests(clubId)
      .then((page) => {
        if (!active) return
        setItems(page.items)
        setError(null)
      })
      .catch((caught: unknown) => active && setError(errorMessage(caught)))
    return () => {
      active = false
    }
  }, [clubId, version])

  async function decide(request: MembershipRequest, decision: 'accept' | 'reject') {
    setBusy(request.id)
    setError(null)
    try {
      await decideMembership(clubId, request.id, decision)
      onChanged(
        decision === 'accept'
          ? `${request.user.displayName} is now a member.`
          : `${request.user.displayName}’s request was declined.`,
      )
    } catch (caught) {
      setError(errorMessage(caught))
    }
    setBusy(null)
  }

  return (
    <section aria-labelledby="pending-requests" className="grid gap-3">
      <h3 id="pending-requests" className="text-lg font-bold">
        Membership requests
      </h3>
      {error && <Alert>{error}</Alert>}
      {!items && !error && <p className="text-sm text-muted-foreground">Loading…</p>}
      {items && items.length === 0 && <p className="text-sm text-muted-foreground">No pending requests.</p>}
      {items && items.length > 0 && (
        <ul aria-label="Membership requests" className="grid gap-2">
          {items.map((request) => (
            <li key={request.id} className="grid gap-2 rounded-xl border px-4 py-3 text-sm">
              <span className="flex flex-wrap items-baseline gap-x-2">
                <Link to={`/users/${request.user.id}`} className="font-semibold hover:underline">
                  {request.user.displayName}
                </Link>
                <span className="text-xs text-muted-foreground">{formatDate(request.createdAt)}</span>
              </span>
              {request.message && <p className="whitespace-pre-wrap break-words">{request.message}</p>}
              <span className="flex gap-2">
                <Button
                  size="sm"
                  disabled={busy !== null}
                  aria-label={`Accept ${request.user.displayName}`}
                  onClick={() => decide(request, 'accept')}
                >
                  Accept
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={busy !== null}
                  aria-label={`Decline ${request.user.displayName}`}
                  onClick={() => decide(request, 'reject')}
                >
                  Decline
                </Button>
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
