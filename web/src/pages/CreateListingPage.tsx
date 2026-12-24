import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useBlocker, useNavigate, useSearchParams, type BlockerFunction } from 'react-router'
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

/** Formda kullanıcının değiştirdiği herhangi bir alan varsa ayrılmadan önce onay istenir. */
function hasUnsavedChanges(values: ListingFormValues, initial: ListingFormValues): boolean {
  if (values.clubId && values.clubId !== initial.clubId) return true
  const samePoint =
    values.point === initial.point ||
    (values.point !== null &&
      initial.point !== null &&
      values.point.lat === initial.point.lat &&
      values.point.lng === initial.point.lng)
  if (!samePoint) return true
  return (Object.keys(initial) as (keyof ListingFormValues)[]).some(
    (key) => key !== 'clubId' && key !== 'point' && values[key] !== initial[key],
  )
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
  const [dirty, setDirty] = useState(false)
  const submittedRef = useRef(false)
  // Formun güncel değerleri: taslak bunların üzerine yazılır. Bağlantıdaki kulüple başlar, yoksa
  // form henüz değer bildirmeden uygulanan bir taslak kulübü düşürürdü.
  const initial = useMemo(() => ({ ...EMPTY_LISTING, clubId }), [clubId])
  const current = useRef<ListingFormValues>(initial)
  const handleValuesChange = useCallback(
    (values: ListingFormValues) => {
      current.current = values
      setDirty(hasUnsavedChanges(values, initial))
    },
    [initial],
  )

  const shouldBlock = useCallback<BlockerFunction>(
    ({ currentLocation, nextLocation }) =>
      dirty && !submittedRef.current && currentLocation.pathname !== nextLocation.pathname,
    [dirty],
  )
  const blocker = useBlocker(shouldBlock)

  useEffect(() => {
    if (!dirty) return
    const onBeforeUnload = (event: BeforeUnloadEvent) => {
      if (submittedRef.current) return
      event.preventDefault()
    }
    window.addEventListener('beforeunload', onBeforeUnload)
    return () => window.removeEventListener('beforeunload', onBeforeUnload)
  }, [dirty])

  function apply(draft: ListingDraft) {
    // Onay beklerken kullanıcı formu değiştirmiş olabilir: güncel değerlerden hesaplanır.
    const next = draftToFormValues(draft, current.current)
    current.current = next
    setDirty(hasUnsavedChanges(next, initial))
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
          className="grid animate-enter gap-3 rounded-xl border border-primary/50 bg-primary/10 px-4 py-3 text-sm"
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
        <p role="status" className="animate-enter rounded-xl border bg-muted px-4 py-3 text-sm">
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
          submittedRef.current = true
          setDirty(false)
          navigate(`/listings/${listing.id}`, { state: { published: true } })
        }}
      />

      {blocker.state === 'blocked' && (
        <div className="fixed inset-0 z-50 flex animate-fade items-center justify-center bg-background/80 p-4 backdrop-blur-xs">
          <div
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="leave-confirm"
            className="grid w-full max-w-md animate-modal gap-4 rounded-card border bg-card p-6 text-card-foreground shadow-lg"
          >
            <div className="grid gap-1.5">
              <h2 id="leave-confirm" className="font-display text-lg font-semibold">
                Leave without publishing?
              </h2>
              <p className="text-sm text-muted-foreground">
                You have unsaved changes in this listing. If you leave now, your draft will be lost.
              </p>
            </div>
            <div className="flex flex-wrap justify-end gap-2">
              <Button variant="outline" onClick={() => blocker.reset()}>
                Stay on page
              </Button>
              <Button onClick={() => blocker.proceed()}>Leave page</Button>
            </div>
          </div>
        </div>
      )}
    </section>
  )
}
