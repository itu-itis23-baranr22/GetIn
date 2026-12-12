import { useId, useState, type FormEvent } from 'react'
import { Link, useLocation } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { leaveClub, MEMBERSHIP_MESSAGE_MAX, requestMembership, type Club } from '@/lib/club-api'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'

interface MembershipPanelProps {
  club: Club
  /** Üyelik değişti; kulüp yeniden yüklenir ve `message` gösterilir. */
  onChanged: (message: string) => void
}

/** Üyelik isteği, bekleyen istek ve kulüpten ayrılma (US-34-S2, FR-17.2, FR-15.5). */
export default function MembershipPanel({ club, onChanged }: MembershipPanelProps) {
  const id = useId()
  const location = useLocation()
  const { status } = useAuth()
  const [writing, setWriting] = useState(false)
  const [message, setMessage] = useState('')
  const [confirmLeave, setConfirmLeave] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const { role, membershipRequestStatus } = club.viewer

  async function run(action: () => Promise<string>) {
    setBusy(true)
    setError(null)
    try {
      onChanged(await action())
    } catch (caught) {
      setError(Object.values(fieldErrorMap(toProblem(caught)))[0] ?? errorMessage(caught))
    }
    setBusy(false)
  }

  function sendRequest(event: FormEvent) {
    event.preventDefault()
    void run(async () => {
      await requestMembership(club.id, message.trim() || null)
      setWriting(false)
      setMessage('')
      return 'Membership requested. The club administrators were notified.'
    })
  }

  function leave() {
    void run(async () => {
      await leaveClub(club.id)
      setConfirmLeave(false)
      return `You left ${club.name}.`
    })
  }

  let body
  if (status !== 'authenticated') {
    body = (
      <p className="text-sm">
        <Link to="/login" state={{ from: location.pathname }} className="font-semibold underline-offset-2 hover:underline">
          Sign in
        </Link>{' '}
        to request membership.
      </p>
    )
  } else if (role !== 'none') {
    body = confirmLeave ? (
      <div className="grid gap-2">
        <p className="text-sm">
          Leave {club.name}? You lose access to members-only events of the club.
        </p>
        <div className="flex gap-2">
          <Button size="sm" disabled={busy} onClick={leave}>
            Confirm leaving
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setConfirmLeave(false)}>
            Cancel
          </Button>
        </div>
      </div>
    ) : (
      <div className="flex flex-wrap items-center gap-3">
        <p className="text-sm font-semibold">
          {role === 'admin' ? 'You are an administrator of this club.' : 'You are a member of this club.'}
        </p>
        <Button size="sm" variant="outline" onClick={() => setConfirmLeave(true)}>
          Leave club
        </Button>
      </div>
    )
  } else if (membershipRequestStatus === 'pending') {
    body = (
      <p role="status" className="text-sm font-semibold">
        Request pending. The club administrators will answer your request.
      </p>
    )
  } else if (writing) {
    body = (
      <form noValidate onSubmit={sendRequest} className="grid gap-2">
        <label htmlFor={id} className="text-sm font-semibold">
          Message to the administrators (optional)
        </label>
        <Textarea
          id={id}
          rows={3}
          maxLength={MEMBERSHIP_MESSAGE_MAX}
          value={message}
          onChange={(event) => setMessage(event.target.value)}
        />
        <span className="text-xs text-muted-foreground">
          {message.trim().length}/{MEMBERSHIP_MESSAGE_MAX} characters
        </span>
        <div className="flex gap-2">
          <Button type="submit" size="sm" disabled={busy}>
            Send request
          </Button>
          <Button type="button" size="sm" variant="ghost" onClick={() => setWriting(false)}>
            Cancel
          </Button>
        </div>
      </form>
    )
  } else {
    body = (
      <div className="flex flex-wrap items-center gap-3">
        {membershipRequestStatus === 'rejected' && (
          <p className="text-sm">Your last request was declined. You can ask again.</p>
        )}
        <Button size="sm" onClick={() => setWriting(true)}>
          Request membership
        </Button>
      </div>
    )
  }

  return (
    <section aria-label="Membership" className="grid gap-3 rounded-card border bg-card p-5 text-card-foreground">
      {body}
      {error && <Alert>{error}</Alert>}
    </section>
  )
}
