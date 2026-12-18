import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import ListingCard from '@/components/discover/ListingCard'
import PageLoader from '@/components/PageLoader'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { getMyListings, type ListingPage } from '@/lib/discover'
import { LISTING_STATUS_LABEL, type ListingStatus } from '@/lib/listings-api'
import { errorMessage } from '@/lib/problem'

const PAGE_SIZE = 20

/** Backend'in `status` için kabul ettiği etkin durumlar (app/models/listing.py ListingStatus). */
const STATUSES: ListingStatus[] = [
  'open',
  'full',
  'started',
  'completed',
  'cancelled',
  'under_review',
  'draft',
]

type Result =
  | { key: string; kind: 'ok'; page: ListingPage }
  | { key: string; kind: 'error'; message: string }

/** Organizatörün kendi ilanları, her durumda, en yenisi önce (US-35; `GET /listings?organizer=me`). */
export default function MyListingsPage() {
  const { user } = useAuth()
  const [status, setStatus] = useState<ListingStatus | null>(null)
  const [pageNumber, setPageNumber] = useState(1)
  const [result, setResult] = useState<Result | null>(null)

  const key = `${user?.id ?? ''}|${status ?? ''}|${pageNumber}`

  useEffect(() => {
    const controller = new AbortController()
    getMyListings({ status, page: pageNumber, pageSize: PAGE_SIZE }, controller.signal)
      .then((page): Result => ({ key, kind: 'ok', page }))
      .catch((caught: unknown): Result => ({ key, kind: 'error', message: errorMessage(caught) }))
      .then((next) => !controller.signal.aborted && setResult(next))
    return () => controller.abort()
  }, [key, status, pageNumber])

  function changeStatus(next: ListingStatus | null) {
    setStatus(next)
    setPageNumber(1)
  }

  // Filtre ya da sayfa değişince eski sonuç gösterilmez (yanıt gelene kadar yükleniyor).
  const current = result?.key === key ? result : null
  const empty = current?.kind === 'ok' && current.page.items.length === 0
  // Sonraki bir sayfa boş geldiyse (ör. ilan başka sekmede iptal edildi) "hiç ilan yok" demek
  // yanlış olur: ilk sayfaya dönülür, yanıt gelene kadar yükleniyor gösterilir.
  if (empty && pageNumber > 1) setPageNumber(1)

  return (
    <section className="mx-auto grid w-full max-w-2xl gap-6 py-12 md:py-20">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="grid gap-2">
          <h1 className="font-display text-4xl font-bold tracking-tight">My listings</h1>
          <p className="text-muted-foreground">Activities you organise, newest first.</p>
        </div>
        {/* İlk yanıt gelene kadar gösterilmez (ilanı olmayanda görünüp kaybolmasın); boş durumda
            yalnızca mesajdaki "Create a listing" bağlantısı kalır. */}
        {result !== null && !empty && (
          <Button asChild size="sm">
            <Link to="/listings/new">Create listing</Link>
          </Button>
        )}
      </div>

      <div role="group" aria-label="Filter by status" className="flex flex-wrap gap-2">
        <Button
          size="sm"
          variant={status === null ? 'default' : 'outline'}
          aria-pressed={status === null}
          onClick={() => changeStatus(null)}
        >
          All
        </Button>
        {STATUSES.map((value) => (
          <Button
            key={value}
            size="sm"
            variant={status === value ? 'default' : 'outline'}
            aria-pressed={status === value}
            onClick={() => changeStatus(value)}
          >
            {LISTING_STATUS_LABEL[value]}
          </Button>
        ))}
      </div>

      {!current || (empty && pageNumber > 1) ? (
        <PageLoader />
      ) : current.kind === 'error' ? (
        <Alert>{current.message}</Alert>
      ) : current.page.items.length === 0 ? (
        <p className="text-muted-foreground">
          {status === null
            ? 'You have not created any listings yet.'
            : `You have no listings with the status “${LISTING_STATUS_LABEL[status]}”.`}{' '}
          <Link
            to="/listings/new"
            className="font-medium text-foreground underline underline-offset-4"
          >
            Create a listing
          </Link>
        </p>
      ) : (
        <>
          <ul className="grid gap-3">
            {current.page.items.map((listing) => (
              <li key={listing.id}>
                <ListingCard listing={listing} showStatus />
              </li>
            ))}
          </ul>

          {current.page.totalItems > PAGE_SIZE && (
            <nav aria-label="Pages" className="flex items-center gap-3 text-sm">
              <Button
                size="sm"
                variant="outline"
                disabled={pageNumber === 1}
                onClick={() => setPageNumber((n) => n - 1)}
              >
                Previous
              </Button>
              <span>
                Page {pageNumber} of {Math.ceil(current.page.totalItems / PAGE_SIZE)}
              </span>
              <Button
                size="sm"
                variant="outline"
                disabled={pageNumber * PAGE_SIZE >= current.page.totalItems}
                onClick={() => setPageNumber((n) => n + 1)}
              >
                Next
              </Button>
            </nav>
          )}
        </>
      )}
    </section>
  )
}
