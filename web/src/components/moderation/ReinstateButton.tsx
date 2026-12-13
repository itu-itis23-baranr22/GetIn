import { useId, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { REASON_MAX, reinstateUser, validateReason, type UserRef } from '@/lib/moderation-api'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'

interface ReinstateButtonProps {
  user: UserRef
  /** Hesap geri açıldı; `message` kullanıcıya gösterilir. */
  onDone: (message: string) => void
  onError: (message: string) => void
}

/** Askıyı ya da yasağı kaldırma (FR-50.3, NFR-20): onay adımı ve zorunlu gerekçe. */
export default function ReinstateButton({ user, onDone, onError }: ReinstateButtonProps) {
  const reasonId = useId()
  const [confirming, setConfirming] = useState(false)
  const [reason, setReason] = useState('')
  const [reasonError, setReasonError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  function close() {
    setConfirming(false)
    setReason('')
    setReasonError(null)
  }

  async function confirm() {
    const invalid = validateReason(reason)
    setReasonError(invalid)
    if (invalid) return
    setBusy(true)
    try {
      await reinstateUser(user.id, reason.trim())
      close()
      onDone(`${user.displayName}’s account was reinstated. They can sign in again.`)
    } catch (caught) {
      const fields = fieldErrorMap(toProblem(caught))
      if (fields.reason) setReasonError(fields.reason)
      else onError(errorMessage(caught))
    }
    setBusy(false)
  }

  if (!confirming) {
    return (
      <Button
        variant="outline"
        size="sm"
        className="justify-self-start"
        aria-label={`Reinstate ${user.displayName}`}
        onClick={() => setConfirming(true)}
      >
        Reinstate account
      </Button>
    )
  }
  return (
    <div className="grid gap-2 rounded-xl border p-3">
      <p className="text-sm">Reinstate {user.displayName}? They can sign in again right away.</p>
      <div className="grid gap-1.5">
        <label htmlFor={reasonId} className="text-sm font-semibold">
          Reinstatement reason
        </label>
        <Textarea
          id={reasonId}
          value={reason}
          maxLength={REASON_MAX}
          rows={2}
          aria-invalid={reasonError !== null}
          aria-describedby={`${reasonId}-help`}
          onChange={(event) => {
            setReason(event.target.value)
            setReasonError(null)
          }}
        />
        <p id={`${reasonId}-help`} className="text-xs text-muted-foreground">
          {reasonError ? (
            <span className="font-semibold text-primary">{reasonError}</span>
          ) : (
            `Required. ${reason.trim().length}/${REASON_MAX} characters. Logged in the audit log.`
          )}
        </p>
      </div>
      <div className="flex gap-2">
        <Button size="sm" disabled={busy} onClick={confirm}>
          Confirm reinstatement
        </Button>
        <Button size="sm" variant="ghost" disabled={busy} onClick={close}>
          Cancel
        </Button>
      </div>
    </div>
  )
}
