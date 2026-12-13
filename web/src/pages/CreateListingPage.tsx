import { useNavigate, useSearchParams } from 'react-router'
import ListingForm from '@/components/ListingForm'
import { EMPTY_LISTING, toCreateInput } from '@/lib/listing-form'
import { createListing } from '@/lib/listings-api'

/** Yeni ilan (US-09; FR-10). Yayımlanınca ilan sayfasına gidilir. */
export default function CreateListingPage() {
  const navigate = useNavigate()
  // Kulüp sayfasındaki "Create official event": /listings/new?clubId=… o kulüp seçili açılır.
  const [params] = useSearchParams()
  const clubId = params.get('clubId') ?? ''

  return (
    <section className="mx-auto grid w-full max-w-2xl gap-6 py-12 md:py-20">
      <div className="grid gap-2">
        <h1 className="font-display text-4xl font-bold tracking-tight">Create a listing</h1>
        <p className="text-muted-foreground">
          Tell people what you are planning. You can change the details until it starts.
        </p>
      </div>
      <ListingForm
        key={clubId}
        initial={{ ...EMPTY_LISTING, clubId }}
        submitLabel="Publish listing"
        submittingLabel="Publishing…"
        cancelTo="/"
        onSubmit={async (values) => {
          const listing = await createListing(toCreateInput(values))
          navigate(`/listings/${listing.id}`, { state: { published: true } })
        }}
      />
    </section>
  )
}
