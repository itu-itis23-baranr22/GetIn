import { useCallback, useMemo, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import ListingAutofill from '@/components/ListingAutofill'
import ListingForm, { type ListingFormFill } from '@/components/ListingForm'
import { Button } from '@/components/ui/button'
import {
  draftFilledCount,
  draftNotes,
  draftToFormValues,
  EMPTY_LISTING,
  FIELD_LABEL,
  overwrittenFields,
  toCreateInput,
  type ListingFormValues,
} from '@/lib/listing-form'
import { createListing, type ListingDraft } from '@/lib/listings-api'

/** Taslak, kullanıcının yazdığı değerlerin üzerine yazacaksa önce onay istenir. */
interface PendingDraft {
  draft: ListingDraft
  fields: string[]
}

function summaryOf(draft: ListingDraft): string {
  const count = draftFilledCount(draft)
  if (count === 0) {
    return 'We could not find any details in your description. Fill the form manually.'
  }
  return `We filled ${count} ${count === 1 ? 'field' : 'fields'}. Check everything before publishing.`
}

/** Yeni ilan (US-09; FR-10). Açıklamadan doldurulabilir (US-27). Yayımlanınca ilan sayfasına gidilir. */
export default function CreateListingPage() {
  const navigate = useNavigate()
  // Kulüp sayfasındaki "Create official event": /listings/new?clubId=… o kulüp seçili açılır.
  const [params] = useSearchParams()
  const clubId = params.get('clubId') ?? ''
  // Taslak forma prop ile verilir; form yeniden kurulmaz (kategoriler ve harita yeniden yüklenmez).
  const [fill, setFill] = useState<ListingFormFill | undefined>(undefined)
  const [pending, setPending] = useState<PendingDraft | null>(null)
  const [summary, setSummary] = useState<string | null>(null)
  // Formun güncel değerleri: taslak bunların üzerine yazılır. Bağlantıdaki kulüple başlar, yoksa
  // form henüz değer bildirmeden uygulanan bir taslak kulübü düşürürdü.
  const initial = useMemo(() => ({ ...EMPTY_LISTING, clubId }), [clubId])
  const current = useRef<ListingFormValues>(initial)
  const handleValuesChange = useCallback((values: ListingFormValues) => {
    current.current = values
  }, [])

  function apply(draft: ListingDraft) {
    // Onay beklerken kullanıcı formu değiştirmiş olabilir: güncel değerlerden hesaplanır.
    const next = draftToFormValues(draft, current.current)
    current.current = next
    setFill((before) => ({
      revision: (before?.revision ?? 0) + 1,
      values: next,
      notes: draftNotes(draft),
    }))
    setPending(null)
    setSummary(summaryOf(draft))
  }

  function handleDraft(draft: ListingDraft) {
    const fields = overwrittenFields(current.current, draftToFormValues(draft, current.current))
    if (fields.length === 0) {
      apply(draft)
      return
    }
    setSummary(null)
    setPending({ draft, fields: [...new Set(fields.map((field) => FIELD_LABEL[field]))] })
  }

  return (
    <section className="mx-auto grid w-full max-w-2xl gap-6 py-12 md:py-20">
      <div className="grid gap-2">
        <h1 className="font-display text-4xl font-bold tracking-tight">Create a listing</h1>
        <p className="text-muted-foreground">
          Tell people what you are planning. You can change the details until it starts.
        </p>
      </div>

      <ListingAutofill onDraft={handleDraft} onStart={() => setPending(null)} />

      {pending && (
        <div
          role="alertdialog"
          aria-labelledby="autofill-confirm"
          className="grid gap-3 rounded-xl border border-primary/50 bg-primary/10 px-4 py-3 text-sm"
        >
          <p id="autofill-confirm">
            This replaces what you entered in: {pending.fields.join(', ')}. Replace it?
          </p>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" onClick={() => apply(pending.draft)}>
              Replace
            </Button>
            <Button size="sm" variant="outline" onClick={() => setPending(null)}>
              Keep my entries
            </Button>
          </div>
        </div>
      )}

      {summary && (
        <p role="status" className="rounded-xl border bg-muted px-4 py-3 text-sm">
          {summary}
        </p>
      )}

      <ListingForm
        initial={initial}
        fill={fill}
        onValuesChange={handleValuesChange}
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
