import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { reinstateUser, type UserRef } from '@/lib/moderation-api'
import { errorMessage } from '@/lib/problem'

interface ReinstateButtonProps {
  user: UserRef
  /** Hesap geri açıldı; `message` kullanıcıya gösterilir. */
  onDone: (message: string) => void
  onError: (message: string) => void
}

/** Askıyı ya da yasağı kaldırma (FR-50.3). Backend gerekçe almaz; yerine onay adımı vardır. */
export default function ReinstateButton({ user, onDone, onError }: ReinstateButtonProps) {
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)

  async function confirm() {
    setBusy(true)
    try {
      await reinstateUser(user.id)
      setConfirming(false)
      onDone(`${user.displayName}’s account was reinstated. They can sign in again.`)
    } catch (caught) {
      onError(errorMessage(caught))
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
      <div className="flex gap-2">
        <Button size="sm" disabled={busy} onClick={confirm}>
          Confirm reinstatement
        </Button>
        <Button size="sm" variant="ghost" onClick={() => setConfirming(false)}>
          Cancel
        </Button>
      </div>
    </div>
  )
}
