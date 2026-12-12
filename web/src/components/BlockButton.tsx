import { useState } from 'react'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { errorMessage } from '@/lib/problem'
import { blockUser, unblockUser } from '@/lib/ratings-api'

/**
 * Herkese açık profilde engelleme (US-40, FR-38): engellenen, engelleyenin ilanlarını keşifte görmez;
 * iki taraf da birbirinin etkinliğine istek gönderemez. Ortak katılımlar kalır. Engellemeden önce onay sorulur.
 */
export default function BlockButton({
  userId,
  displayName,
  blocked,
  onChange,
}: {
  userId: string
  displayName: string
  blocked: boolean
  onChange: (blocked: boolean) => void
}) {
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function run(next: boolean) {
    if (busy) return
    setBusy(true)
    setError(null)
    try {
      await (next ? blockUser(userId) : unblockUser(userId))
      setConfirming(false)
      onChange(next)
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setBusy(false)
    }
  }

  if (blocked) {
    return (
      <div className="grid gap-2">
        {error && <Alert>{error}</Alert>}
        <div className="flex flex-wrap items-center gap-3">
          <span className="text-sm text-muted-foreground">You blocked {displayName}.</span>
          <Button variant="outline" size="sm" disabled={busy} onClick={() => run(false)}>
            {busy ? 'Unblocking…' : 'Unblock'}
          </Button>
        </div>
      </div>
    )
  }

  if (!confirming) {
    return (
      <Button variant="ghost" size="sm" className="justify-self-start" onClick={() => setConfirming(true)}>
        Block {displayName}
      </Button>
    )
  }

  return (
    <div className="grid gap-2 rounded-xl border p-4">
      {error && <Alert>{error}</Alert>}
      <p className="text-sm">
        Block {displayName}? They will not see your activities in discovery, and neither of you can
        request to join the other’s activities. Activities you already share are not affected.
      </p>
      <div className="flex flex-wrap gap-3">
        <Button size="sm" disabled={busy} onClick={() => run(true)}>
          {busy ? 'Blocking…' : 'Yes, block'}
        </Button>
        <Button size="sm" variant="ghost" disabled={busy} onClick={() => setConfirming(false)}>
          Cancel
        </Button>
      </div>
    </div>
  )
}
