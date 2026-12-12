import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { listClubs, type Club, type Page } from '@/lib/club-api'
import { errorMessage } from '@/lib/problem'

const PAGE_SIZE = 20

type Load = { key: string; page: Page<Club> } | { key: string; error: string }

/** Onaylanmış kulüpler (FR-17), ada göre; arama Türkçe harflere duyarsız. */
export default function ClubsPage() {
  const { status } = useAuth()
  const [input, setInput] = useState('')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const [load, setLoad] = useState<Load | null>(null)
  const key = `${q}|${page}`

  useEffect(() => {
    let active = true
    listClubs(q, page, PAGE_SIZE)
      .then((result): Load => ({ key, page: result }))
      .catch((error: unknown): Load => ({ key, error: errorMessage(error) }))
      .then((next) => active && setLoad(next))
    return () => {
      active = false
    }
  }, [q, page, key])

  const current = load?.key === key ? load : null
  const pages = current && 'page' in current ? Math.max(1, Math.ceil(current.page.totalItems / PAGE_SIZE)) : 1

  function search(event: FormEvent) {
    event.preventDefault()
    setQ(input.trim())
    setPage(1)
  }

  return (
    <section className="grid gap-6 py-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="grid gap-1">
          <h1 className="font-display text-4xl font-bold tracking-tight">Clubs</h1>
          <p className="text-muted-foreground">Student clubs and their official events.</p>
        </div>
        {status === 'authenticated' && (
          <Button asChild variant="outline">
            <Link to="/clubs/new">Request a club</Link>
          </Button>
        )}
      </div>

      <form role="search" onSubmit={search} className="flex max-w-xl gap-2">
        <Input
          aria-label="Search clubs"
          placeholder="Search by name"
          value={input}
          maxLength={100}
          onChange={(event) => setInput(event.target.value)}
        />
        <Button type="submit">Search</Button>
      </form>

      {!current && <p className="text-sm text-muted-foreground">Loading…</p>}
      {current && 'error' in current && <Alert>{current.error}</Alert>}
      {current && 'page' in current && current.page.items.length === 0 && (
        <p className="text-sm text-muted-foreground">
          {q ? `No clubs match “${q}”.` : 'No clubs yet.'}
        </p>
      )}
      {current && 'page' in current && current.page.items.length > 0 && (
        <ul aria-label="Clubs" className="grid gap-4 md:grid-cols-2">
          {current.page.items.map((club) => (
            <li key={club.id} className="grid gap-2 rounded-card border bg-card p-5 text-card-foreground">
              <Link to={`/clubs/${club.id}`} className="font-display text-xl font-bold hover:underline">
                {club.name}
              </Link>
              <p className="text-sm text-muted-foreground">
                {club.university.name} · {club.memberCount} {club.memberCount === 1 ? 'member' : 'members'}
              </p>
              <p className="line-clamp-2 text-sm">{club.description}</p>
            </li>
          ))}
        </ul>
      )}
      {pages > 1 && (
        <nav aria-label="Pagination" className="flex items-center gap-3 text-sm">
          <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <span className="text-muted-foreground">
            Page {page} of {pages}
          </span>
          <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>
            Next
          </Button>
        </nav>
      )}
    </section>
  )
}
