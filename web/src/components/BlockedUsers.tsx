import { useState } from 'react'
import { Link } from 'react-router'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import type { UserSummary } from '@/lib/listings-api'
import { errorMessage } from '@/lib/problem'
import { getMyBlocks, unblockUser } from '@/lib/ratings-api'

type Load =
  | { kind: 'loading' }
  | { kind: 'ok'; users: UserSummary[]; total: number }
  | { kind: 'error'; message: string }

/**
 * Kendi profilimde engellediğim kullanıcılar (US-40); en son engellenen önce, buradan kaldırılabilir.
 * Liste profil her açıldığında değil, istenince yüklenir.
 */
export default function BlockedUsers() {
  const [load, setLoad] = useState<Load | null>(null)
  const [busyFor, setBusyFor] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function show() {
    setLoad({ kind: 'loading' })
    try {
      const page = await getMyBlocks()
      setLoad({ kind: 'ok', users: page.items, total: page.totalItems })
    } catch (caught) {
      setLoad({ kind: 'error', message: errorMessage(caught) })
    }
  }

  async function unblock(userId: string) {
    if (busyFor || load?.kind !== 'ok') return
    setBusyFor(userId)
    setError(null)
    try {
      await unblockUser(userId)
      setLoad((current) =>
        current?.kind === 'ok'
          ? {
              kind: 'ok',
              users: current.users.filter((user) => user.id !== userId),
              total: current.total - 1,
            }
          : current,
      )
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setBusyFor(null)
    }
  }

  if (!load) {
    return (
      <Button variant="ghost" size="sm" className="justify-self-start" onClick={show}>
        Blocked users
      </Button>
    )
  }

  return (
    <section aria-label="Blocked users" className="grid gap-3">
      <h2 className="text-xs font-bold tracking-[0.12em] text-muted-foreground uppercase">
        Blocked users
      </h2>
      {error && <Alert>{error}</Alert>}
      {load.kind === 'loading' ? (
        <p role="status" className="text-sm text-muted-foreground">
          Loading…
        </p>
      ) : load.kind === 'error' ? (
        <Alert>{load.message}</Alert>
      ) : load.users.length === 0 ? (
        <p className="text-sm text-muted-foreground">You have not blocked anyone.</p>
      ) : (
        <ul className="grid gap-2 rounded-card border bg-card p-4 text-card-foreground">
          {load.users.map((user) => (
            <li key={user.id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
              <Link to={`/users/${user.id}`} className="font-medium underline-offset-4 hover:underline">
                {user.displayName}
              </Link>
              <Button
                variant="outline"
                size="sm"
                disabled={busyFor !== null}
                aria-label={`Unblock ${user.displayName}`}
                onClick={() => unblock(user.id)}
              >
                {busyFor === user.id ? 'Unblocking…' : 'Unblock'}
              </Button>
            </li>
          ))}
          {load.total > load.users.length && (
            <li className="text-xs text-muted-foreground">
              Showing the latest {load.users.length} of {load.total}.
            </li>
          )}
        </ul>
      )}
    </section>
  )
}
