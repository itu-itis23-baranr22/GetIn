import { useEffect, useId, useRef, useState, type FormEvent } from 'react'
import { Link, useLocation, useParams } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import AfterActivityPanel from '@/components/AfterActivityPanel'
import JoinPanel from '@/components/JoinPanel'
import MessageBoard from '@/components/MessageBoard'
import OrganizerPanel from '@/components/OrganizerPanel'
import PageLoader from '@/components/PageLoader'
import ReportDialog from '@/components/ReportDialog'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  AUDIENCE_LABEL,
  DIFFICULTY_LABEL,
  formatDuration,
  formatStart,
  REASON_MAX,
} from '@/lib/listing-form'
import {
  cancelListing,
  getListing,
  LISTING_STATUS_LABEL,
  minimumLabel,
  type ListingDetail,
} from '@/lib/listings-api'
import { errorMessage, toProblem } from '@/lib/problem'
import { trustLabel } from '@/lib/profile'

/**
 * `key`: sonucun ait olduğu ilan ve oturum (`ilanId|durum|kullanıcıId`). Yanıt, sayfa ya da
 * oturum değiştikten sonra gelirse ekranda gösterilmez.
 */
type Result =
  | { key: string; kind: 'ok'; listing: ListingDetail }
  | { key: string; kind: 'not-found' }
  | { key: string; kind: 'error'; message: string }

const DAY_MS = 24 * 60 * 60 * 1000

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-1 border-b py-4 last:border-b-0 sm:grid-cols-[10rem_1fr]">
      <dt className="text-xs font-bold tracking-[0.12em] text-muted-foreground uppercase">{label}</dt>
      <dd className="text-sm">{children}</dd>
    </div>
  )
}

function CancelPanel({
  listing,
  onCancelled,
}: {
  listing: ListingDetail
  onCancelled: (listing: ListingDetail, message: string) => void
}) {
  const reasonId = useId()
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  // Panel açıldığı anda hesaplanır (render saf kalsın).
  const [startsWithinADay, setStartsWithinADay] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setSubmitting(true)
    setError(null)
    try {
      const result = await cancelListing(listing.id, reason.trim() || null)
      const notified =
        result.notifiedUsers === 0
          ? 'Nobody had joined yet.'
          : `${result.notifiedUsers} ${result.notifiedUsers === 1 ? 'person was' : 'people were'} notified.`
      const late = result.lateCancellation
        ? ' This was a last-minute cancellation and lowers your trust score.'
        : ''
      onCancelled(result.listing, `Listing cancelled. ${notified}${late}`)
    } catch (caught) {
      setSubmitting(false)
      setError(errorMessage(caught))
    }
  }

  if (!open) {
    return (
      <Button
        type="button"
        variant="outline"
        onClick={() => {
          setStartsWithinADay(new Date(listing.startTime).getTime() - Date.now() < DAY_MS)
          setOpen(true)
        }}
      >
        Cancel listing
      </Button>
    )
  }
  return (
    <form onSubmit={handleSubmit} className="grid w-full gap-3 rounded-card border p-4">
      {error && <Alert>{error}</Alert>}
      <p className="text-sm">
        Participants and people on the waitlist will be notified.
        {startsWithinADay &&
          ' The activity starts in less than 24 hours: if anyone has joined, this counts as a last-minute cancellation and lowers your trust score.'}
      </p>
      <label htmlFor={reasonId} className="text-sm font-medium">
        Reason (optional)
      </label>
      <textarea
        id={reasonId}
        rows={2}
        maxLength={REASON_MAX}
        value={reason}
        onChange={(event) => setReason(event.target.value)}
        className="w-full rounded-xl border bg-card px-4 py-3 text-sm text-card-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring"
      />
      <div className="flex flex-wrap gap-3">
        <Button type="submit" disabled={submitting}>
          {submitting ? 'Cancelling…' : 'Confirm cancellation'}
        </Button>
        <Button type="button" variant="ghost" onClick={() => setOpen(false)} disabled={submitting}>
          Keep listing
        </Button>
      </div>
    </form>
  )
}

/**
 * İlan detayı (US-12; FR-13). Tam buluşma noktası yalnızca API döndürdüğünde (organizatör ve
 * onaylı katılımcılar) gösterilir; diğerleri ilçeyi görür. Organizatör buradan düzenler ve iptal
 * eder (US-10, US-11).
 */
export default function ListingDetailPage() {
  const { listingId = '' } = useParams()
  const location = useLocation()
  const published = (location.state as { published?: boolean } | null)?.published === true
  const { status, user } = useAuth()
  const userId = user?.id ?? null
  const [result, setResult] = useState<Result | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  // Katılım işlemlerinden sonra ilan yeniden istenir; eski görüntü yenisi gelene kadar ekranda kalır.
  const [reloadToken, setReloadToken] = useState(0)
  // Yanıt `viewer` rolünü ve tam adresi oturuma göre döndürür (FR-13). Oturum kapanınca (süre dolması,
  // askıya alma) ya da hesap değişince ilan yeniden istenir; eski rol ve adres ekranda kalmaz.
  const key = `${listingId}|${status}|${userId ?? ''}`
  // En güncel anahtar: bir işlem sürerken sayfa ya da oturum değiştiyse sonucu yok saymak için.
  const latestKey = useRef(key)
  useEffect(() => {
    latestKey.current = key
  }, [key])

  useEffect(() => {
    // Oturum doğrulanırken istek atılmaz: yanıt birazdan değişecek oturuma göre olurdu.
    if (status === 'loading') return
    let active = true
    getListing(listingId)
      .then((listing): Result => ({ key, kind: 'ok', listing }))
      .catch((error: unknown): Result => {
        const code = toProblem(error)?.status
        if (code === 404 || code === 422) return { key, kind: 'not-found' }
        return { key, kind: 'error', message: errorMessage(error) }
      })
      .then((next) => active && setResult(next))
    return () => {
      active = false
    }
  }, [listingId, status, key, reloadToken])

  if (!result || result.key !== key) return <PageLoader />
  if (result.kind === 'not-found') {
    return (
      <section className="grid justify-items-start gap-4 py-24">
        <p className="text-xs font-bold uppercase tracking-[0.16em] text-primary">404</p>
        <h1 className="font-display text-4xl font-bold tracking-tight">Listing not found</h1>
        <p className="text-muted-foreground">
          This listing does not exist or is no longer available.
        </p>
        <Button asChild>
          <Link to="/">Back to home</Link>
        </Button>
      </section>
    )
  }
  if (result.kind === 'error') {
    return (
      <section className="mx-auto grid w-full max-w-2xl gap-4 py-12">
        <Alert>{result.message}</Alert>
      </section>
    )
  }

  const { listing } = result

  /** Katılım işleminden sonra: mesajı göster, ilanı yeniden yükle. */
  function handleChanged(text: string) {
    // Bu render'ın anahtarı; işlem başladıktan sonra oturum değiştiyse sonuç eskidir.
    if (latestKey.current !== key) return
    setMessage(text)
    setReloadToken((current) => current + 1)
  }
  const isOrganizer = listing.viewer.role === 'organizer'
  const canReport = status === 'authenticated' && !isOrganizer
  const changeable =
    isOrganizer &&
    (listing.status === 'open' || listing.status === 'full') &&
    listing.moderationStatus !== 'removed'
  // Panoyu yalnızca organizatör ve onaylı katılımcılar görür; iptal edilen etkinlikte pano yoktur.
  const showBoard =
    (isOrganizer || listing.viewer.role === 'participant') && listing.status !== 'cancelled'
  const { organizer } = listing

  return (
    <section className="mx-auto grid w-full max-w-2xl gap-6 py-12 md:py-20">
      {published && !message && <Alert>Your listing is published.</Alert>}
      {message && <Alert>{message}</Alert>}
      {/* #171: yalnızca sistemin iptalinde neden gelir. */}
      {listing.status === 'cancelled' && listing.cancelReason && (
        <Alert>This activity was cancelled automatically: {listing.cancelReason}.</Alert>
      )}
      {isOrganizer && listing.moderationStatus === 'under_review' && (
        <Alert>
          This listing is under review and hidden from discovery until a moderator checks it.
        </Alert>
      )}

      <div className="grid gap-2">
        <p className="text-xs font-bold uppercase tracking-[0.16em] text-primary">
          {listing.category.name} · {LISTING_STATUS_LABEL[listing.status]}
        </p>
        <h1 className="font-display text-4xl font-bold tracking-tight">{listing.title}</h1>
        {listing.club && (
          <p className="text-sm">
            Official event of{' '}
            <Link
              to={`/clubs/${listing.club.id}`}
              className="font-semibold text-secondary underline-offset-4 hover:underline"
            >
              {listing.club.name}
            </Link>
            {listing.audience === 'club_members' && (
              <span className="ml-2 rounded-full bg-muted px-2.5 py-0.5 text-xs font-semibold text-muted-foreground">
                Club members only
              </span>
            )}
          </p>
        )}
        <p className="text-muted-foreground">
          {formatStart(listing.startTime)} · {formatDuration(listing.durationMinutes)}
        </p>
      </div>

      {(changeable || canReport) && (
        <div className="flex flex-wrap items-start gap-3">
          {changeable && (
            <>
              <Button asChild>
                <Link to={`/listings/${listing.id}/edit`}>Edit listing</Link>
              </Button>
              <CancelPanel
                listing={listing}
                onCancelled={(next, text) => {
                  if (latestKey.current !== key) return // İptal sürerken oturum değişti.
                  setResult({ key, kind: 'ok', listing: next })
                  setMessage(text)
                }}
              />
            </>
          )}
          {canReport && <ReportDialog targetType="listing" targetId={listing.id} />}
        </div>
      )}

      {isOrganizer ? (
        <OrganizerPanel key={`organizer|${key}`} listing={listing} onChanged={handleChanged} />
      ) : (
        <JoinPanel key={`join|${key}`} listing={listing} onChanged={handleChanged} />
      )}
      {showBoard && <MessageBoard key={`board|${key}`} listingId={listing.id} listing={listing} />}
      <AfterActivityPanel key={`after|${key}`} listing={listing} />

      <p className="whitespace-pre-line">{listing.description}</p>

      <dl className="rounded-card border bg-card px-6 text-card-foreground">
        <Row label="Where">
          {listing.exactLocation ? (
            <span className="grid gap-1">
              <span>{listing.exactLocation.address}</span>
              <a
                className="text-primary underline-offset-4 hover:underline"
                href={`https://www.openstreetmap.org/?mlat=${listing.exactLocation.lat}&mlon=${listing.exactLocation.lng}#map=17/${listing.exactLocation.lat}/${listing.exactLocation.lng}`}
                target="_blank"
                rel="noreferrer"
              >
                Open on the map
              </a>
              <span className="text-xs text-muted-foreground">
                {listing.publicArea.district}, {listing.publicArea.city}
              </span>
            </span>
          ) : (
            <span className="grid gap-1">
              <span>
                {listing.publicArea.district}, {listing.publicArea.city}
              </span>
              <span className="text-xs text-muted-foreground">
                The exact meeting point is shared with approved participants.
              </span>
            </span>
          )}
        </Row>
        <Row label="Places">
          {listing.waitlistOnly
            ? `Full (${listing.capacity} people) · waitlist open`
            : `${listing.placesLeft} of ${listing.capacity} left`}
        </Row>
        {listing.minParticipants !== null && (
          <Row label="Minimum">
            {listing.status === 'open' || listing.status === 'full' ? (
              <span className="grid gap-1">
                <span>{minimumLabel(listing)}</span>
                <span className="text-xs text-muted-foreground">
                  Including the organizer. If fewer people have joined 3 hours before the start, the
                  activity is cancelled automatically.
                </span>
              </span>
            ) : (
              `${listing.minParticipants} people`
            )}
          </Row>
        )}
        <Row label="Difficulty">{DIFFICULTY_LABEL[listing.difficulty]}</Row>
        <Row label="Cost">
          {listing.cost.type === 'free'
            ? 'Free'
            : `About ${listing.cost.amountPerPerson} TRY per person`}
        </Row>
        <Row label="Joining">
          {listing.joinMode === 'open' ? 'Join right away' : 'The organizer approves requests'}
          {listing.audience !== 'everyone' && (
            <span className="block text-xs text-muted-foreground">
              {listing.audience === 'one_university'
                ? `Only students of ${listing.restrictedUniversity?.name ?? 'one university'}`
                : listing.audience === 'club_members'
                  ? `Only members of ${listing.club?.name ?? 'the club'}`
                  : AUDIENCE_LABEL[listing.audience]}
            </span>
          )}
        </Row>
        {listing.requirements && <Row label="Requirements">{listing.requirements}</Row>}
        <Row label="Organizer">
          <span className="flex flex-wrap items-center gap-2">
            <Link
              to={isOrganizer ? '/profile' : `/users/${organizer.id}`}
              className="font-medium underline-offset-4 hover:underline"
            >
              {organizer.displayName}
            </Link>
            <span className="text-muted-foreground">{trustLabel(organizer.trust)}</span>
            {organizer.verifiedStudent && (
              <span className="font-semibold text-secondary">
                ✓ Verified student · {organizer.verifiedStudent.universityName}
              </span>
            )}
            {organizer.trust.oftenCancels && (
              <span className="rounded-full border border-primary/50 bg-primary/10 px-3 py-0.5 text-xs font-semibold">
                Often cancels
              </span>
            )}
          </span>
        </Row>
      </dl>
    </section>
  )
}
