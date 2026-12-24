import { useEffect, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { getMyClubs, listClubs, type Club, type Page } from '@/lib/club-api'
import { errorMessage } from '@/lib/problem'

const PAGE_SIZE = 20

type Load = { key: string; page: Page<Club> } | { key: string; error: string }

type MyLoad = { clubs: Club[] } | { error: string }

function readPage(value: string | null): number {
  if (!value) return 1
  const parsed = Number(value)
  return Number.isInteger(parsed) && parsed >= 1 ? parsed : 1
}

function writeClubParams(q: string, page: number): URLSearchParams {
  const params = new URLSearchParams()
  if (q) params.set('q', q)
  if (page > 1) params.set('page', String(page))
  return params
}

/** Kullanıcının kulüple ilişkisi; ziyaretçide ve ilişki yoksa boş. */
function relation({ viewer }: Club): string | null {
  if (viewer.role === 'admin') return 'Administrator'
  if (viewer.role === 'member') return 'Member'
  return viewer.membershipRequestStatus === 'pending' ? 'Request pending' : null
}

function ClubList({ clubs, label }: { clubs: Club[]; label: string }) {
  return (
    <ul aria-label={label} className="grid gap-4 md:grid-cols-2">
      {clubs.map((club) => {
        const badge = relation(club)
        return (
          <li
            key={club.id}
            className="grid content-start gap-2 rounded-card border bg-card p-5 text-card-foreground"
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <Link to={`/clubs/${club.id}`} className="font-display text-xl font-bold hover:underline">
                {club.name}
              </Link>
              {badge && <span className="rounded-full border px-2 py-0.5 text-xs font-semibold">{badge}</span>}
            </div>
            <p className="text-sm text-muted-foreground">
              {club.university.name} · {club.memberCount} {club.memberCount === 1 ? 'member' : 'members'}
            </p>
            <p className="line-clamp-2 max-h-10 self-start text-sm leading-5">{club.description}</p>
          </li>
        )
      })}
    </ul>
  )
}

/**
 * Onaylanmış kulüpler (FR-17), ada göre; arama Türkçe harflere duyarsız. Arama ve sayfa numarası
 * URL'de tutulur (`?q=...&page=...`). Giriş yapan kullanıcı önce üyesi olduğu kulüpleri, altında
 * katılabileceklerini görür; arama hepsinde yapılır.
 */
export default function ClubsPage() {
  const { status } = useAuth()
  const [params, setParams] = useSearchParams()
  const q = (params.get('q') ?? '').trim()
  const page = readPage(params.get('page'))
  const [input, setInput] = useState(q)
  const [syncedQ, setSyncedQ] = useState(q)
  if (q !== syncedQ) {
    setSyncedQ(q)
    setInput(q)
  }
  const [load, setLoad] = useState<Load | null>(null)
  const [mine, setMine] = useState<MyLoad | null>(null)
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

  useEffect(() => {
    if (status !== 'authenticated') return
    let active = true
    getMyClubs(null)
      .then((result): MyLoad => ({ clubs: result.items }))
      .catch((error: unknown): MyLoad => ({ error: errorMessage(error) }))
      .then((next) => active && setMine(next))
    return () => {
      active = false
    }
  }, [status])

  const current = load?.key === key ? load : null
  const sections = status === 'authenticated' && !q
  const pages = current && 'page' in current ? Math.max(1, Math.ceil(current.page.totalItems / PAGE_SIZE)) : 1

  // Üyesi olunanlar üst bölümde. Sayfalama sunucuda olduğu için bir sayfada daha az kulüp kalabilir.
  const items = current && 'page' in current ? current.page.items : []
  const shown = sections ? items.filter((club) => club.viewer.role === 'none') : items
  const emptyText = q
    ? `No clubs match “${q}”.`
    : items.length === 0
      ? 'No clubs yet.'
      : pages > 1
        ? 'You are already a member of the clubs on this page.'
        : 'You are already a member of every club.'

  function search(event: FormEvent) {
    event.preventDefault()
    setParams(writeClubParams(input.trim(), 1))
  }

  function goToPage(nextPage: number) {
    setParams(writeClubParams(q, nextPage))
    try {
      window.scrollTo(0, 0)
    } catch {
      // jsdom does not implement window.scrollTo
    }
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

      {sections && (
        <section aria-labelledby="my-clubs" className="grid gap-4">
          <h2 id="my-clubs" className="font-display text-2xl font-bold">
            My clubs
          </h2>
          {!mine && <p className="text-sm text-muted-foreground">Loading…</p>}
          {mine && 'error' in mine && <Alert>{mine.error}</Alert>}
          {mine && 'clubs' in mine &&
            (mine.clubs.length > 0 ? (
              <ClubList clubs={mine.clubs} label="My clubs" />
            ) : (
              <p className="text-sm text-muted-foreground">You are not a member of a club yet.</p>
            ))}
        </section>
      )}

      {sections && <h2 className="font-display text-2xl font-bold">Clubs you can join</h2>}
      {!current && <p className="text-sm text-muted-foreground">Loading…</p>}
      {current && 'error' in current && <Alert>{current.error}</Alert>}
      {current && 'page' in current && shown.length === 0 && (
        <p className="text-sm text-muted-foreground">{emptyText}</p>
      )}
      {shown.length > 0 && <ClubList clubs={shown} label={sections ? 'Clubs you can join' : 'Clubs'} />}
      {pages > 1 && (
        <nav aria-label="Pagination" className="flex items-center gap-3 text-sm">
          <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => goToPage(page - 1)}>
            Previous
          </Button>
          <span className="text-muted-foreground">
            Page {page} of {pages}
          </span>
          <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => goToPage(page + 1)}>
            Next
          </Button>
        </nav>
      )}
    </section>
  )
}
