import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { Badge, Pager } from '@/components/moderation/parts'
import ReinstateButton from '@/components/moderation/ReinstateButton'
import { Alert } from '@/components/ui/alert'
import { formatDateTime, getSuspensions, type Page, type SuspendedUser } from '@/lib/moderation-api'
import { errorMessage } from '@/lib/problem'

const PAGE_SIZE = 20

/** Askıdaki ve yasaklı kullanıcılar (FR-50.3): kim, ne zamana kadar, neden, kimin kararıyla. */
export default function SuspendedUsersPage() {
  const [page, setPage] = useState(1)
  const [version, setVersion] = useState(0)
  const [list, setList] = useState<Page<SuspendedUser> | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [message, setMessage] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    getSuspensions(page, PAGE_SIZE)
      .then((result) => {
        if (!active) return
        setList(result)
        setError(null)
      })
      .catch((caught: unknown) => active && setError(errorMessage(caught)))
    return () => {
      active = false
    }
  }, [page, version])

  function reinstated(text: string) {
    setMessage(text)
    setError(null)
    setVersion((current) => current + 1)
  }

  return (
    <section aria-labelledby="suspended-title" className="grid content-start gap-4 rounded-card border bg-card p-6 text-card-foreground">
      <div className="grid gap-1">
        <h2 id="suspended-title" className="font-display text-2xl font-bold">
          Suspended users
        </h2>
        <p className="text-sm text-muted-foreground">
          Suspended and banned accounts, newest decision first. Expired suspensions are not listed.
        </p>
      </div>
      {message && (
        <p role="status" className="rounded-xl bg-muted px-4 py-3 text-sm font-semibold">
          {message}
        </p>
      )}
      {error && <Alert>{error}</Alert>}
      {!list && !error && <p className="text-sm text-muted-foreground">Loading…</p>}
      {list && list.items.length === 0 && (
        <p className="text-sm text-muted-foreground">No suspended or banned accounts.</p>
      )}
      {list && list.items.length > 0 && (
        <ul aria-label="Suspended users" className="grid gap-3">
          {list.items.map((entry) => (
            <li key={entry.user.id} className="grid gap-2 rounded-xl border px-4 py-3 text-sm">
              <span className="flex flex-wrap items-center gap-2">
                <Link
                  to={`/users/${encodeURIComponent(entry.user.id)}`}
                  className="font-semibold underline-offset-2 hover:underline"
                >
                  {entry.user.displayName}
                </Link>
                <Badge tone="warn">{entry.status === 'banned' ? 'Banned' : 'Suspended'}</Badge>
                <span className="text-muted-foreground">
                  {entry.until ? `until ${formatDateTime(entry.until)}` : 'permanently'}
                </span>
              </span>
              {entry.reason && (
                <span>
                  <span className="font-semibold">Reason:</span> {entry.reason}
                </span>
              )}
              <span className="text-xs text-muted-foreground">
                {entry.decidedBy ? `Decided by ${entry.decidedBy.displayName}` : 'Decided by a former moderator'}
                {entry.decidedAt && ` · ${formatDateTime(entry.decidedAt)}`}
              </span>
              <ReinstateButton user={entry.user} onDone={reinstated} onError={setError} />
            </li>
          ))}
        </ul>
      )}
      {list && <Pager page={page} pageSize={PAGE_SIZE} totalItems={list.totalItems} onPage={setPage} />}
    </section>
  )
}
