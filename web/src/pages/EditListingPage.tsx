import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import ListingForm from '@/components/ListingForm'
import PageLoader from '@/components/PageLoader'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { toFormValues, toUpdateInput, type ListingFormValues } from '@/lib/listing-form'
import { getListing, updateListing, type ListingDetail } from '@/lib/listings-api'
import { errorMessage } from '@/lib/problem'

type Loaded =
  | { kind: 'ok'; listing: ListingDetail; initial: ListingFormValues }
  | { kind: 'error'; message: string }

/** Kendi ilanını düzenleme (US-10; FR-11): yalnızca organizatör, başlamadan önce. */
export default function EditListingPage() {
  const { listingId = '' } = useParams()
  const navigate = useNavigate()
  const [loaded, setLoaded] = useState<Loaded | null>(null)

  useEffect(() => {
    let active = true
    getListing(listingId)
      .then((listing): Loaded => ({ kind: 'ok', listing, initial: toFormValues(listing) }))
      .catch((error: unknown): Loaded => ({ kind: 'error', message: errorMessage(error) }))
      .then((next) => active && setLoaded(next))
    return () => {
      active = false
    }
  }, [listingId])

  if (!loaded) return <PageLoader />
  if (loaded.kind === 'error') {
    return (
      <section className="mx-auto grid w-full max-w-2xl gap-4 py-12">
        <Alert>{loaded.message}</Alert>
      </section>
    )
  }

  const { listing, initial } = loaded
  const editable =
    listing.viewer.role === 'organizer' && (listing.status === 'open' || listing.status === 'full')
  if (!editable) {
    return (
      <section className="mx-auto grid w-full max-w-2xl gap-4 py-12">
        <Alert>
          {listing.viewer.role === 'organizer'
            ? 'This listing can no longer be changed.'
            : 'Only the organizer can change this listing.'}
        </Alert>
        <div>
          <Button asChild variant="outline">
            <Link to={`/listings/${listing.id}`}>Back to listing</Link>
          </Button>
        </div>
      </section>
    )
  }

  return (
    <section className="mx-auto grid w-full max-w-2xl gap-6 py-12 md:py-20">
      <div className="grid gap-2">
        <h1 className="font-display text-4xl font-bold tracking-tight">Edit listing</h1>
        <p className="text-muted-foreground">
          If you change the date, time or meeting point, approved participants are notified and can
          leave without a penalty.
        </p>
      </div>
      <ListingForm
        initial={initial}
        submitLabel="Save changes"
        submittingLabel="Saving…"
        cancelTo={`/listings/${listing.id}`}
        mode="edit"
        club={listing.club}
        minParticipantsRules={{
          initial: listing.minParticipants,
          initialStart: listing.startTime,
          // Sayılan kişi organizatörü de içerir; 1'den fazlaysa biri katılmıştır.
          someoneJoined: listing.participantCount > 1,
        }}
        onSubmit={async (values) => {
          const patch = toUpdateInput(initial, values)
          if (Object.keys(patch).length > 0) await updateListing(listing.id, patch)
          navigate(`/listings/${listing.id}`)
        }}
      />
    </section>
  )
}
