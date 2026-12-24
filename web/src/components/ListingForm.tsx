import {
  lazy,
  Suspense,
  useEffect,
  useId,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from 'react'
import { Link } from 'react-router'
import TextField from '@/components/TextField'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { getCategories, type Category } from '@/lib/auth-api'
import { getMyClubs, type Club } from '@/lib/club-api'
import {
  ADDRESS_MAX,
  AUDIENCE_LABEL,
  CAPACITY_MAX,
  CAPACITY_MIN,
  DESCRIPTION_MAX,
  DIFFICULTY_LABEL,
  DURATION_MAX,
  DURATION_MIN,
  JOIN_MODE_LABEL,
  joinStart,
  mapServerErrors,
  minParticipantsLocked,
  nowInIstanbul,
  REQUIREMENTS_MAX,
  splitStart,
  validateListing,
  type ListingFormErrors,
  type ListingFormNotes,
  type ListingFormValues,
  type MinParticipantsRules,
} from '@/lib/listing-form'
import { getUniversities, type ListingDetail, type University } from '@/lib/listings-api'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'

// Leaflet yalnızca formu açan sayfada yüklenir.
const LocationPicker = lazy(() => import('@/components/LocationPicker'))

const SELECT_CLASS =
  'h-11 w-full rounded-xl border bg-card px-3 text-sm text-card-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring aria-invalid:border-primary'
const TEXTAREA_CLASS =
  'w-full rounded-xl border bg-card px-4 py-3 text-sm text-card-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring aria-invalid:border-primary'

function FieldShell({
  id,
  label,
  error,
  hint,
  children,
}: {
  id: string
  label: string
  error?: string
  hint?: ReactNode
  children: ReactNode
}) {
  return (
    <div className="grid gap-1.5">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      {children}
      {hint && (
        <p id={`${id}-hint`} className="text-xs text-muted-foreground">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="text-xs text-primary">
          {error}
        </p>
      )}
    </div>
  )
}

/**
 * Uyarısı olan alanı (ör. açıklamadan doldurulamayan) çerçeveyle öne çıkarır. Sarmalayıcı her zaman
 * çizilir, yalnızca sınıfı değişir: uyarı kalkınca alan yeniden kurulup odağını kaybetmesin.
 */
function Noted({ note, children }: { note?: string; children: ReactNode }) {
  return (
    <div
      data-note={note ? '' : undefined}
      className={
        note ? 'grid gap-5 rounded-2xl border border-dashed border-primary/60 p-3' : 'contents'
      }
    >
      {children}
    </div>
  )
}

/** Uyarısı bu alanla birlikte kalkan alanlar (ör. tutar yazılınca ücret uyarısı). */
const NOTE_OF: Partial<Record<keyof ListingFormValues, keyof ListingFormValues>> = {
  costAmount: 'costType',
}

interface ListingFormProps {
  initial: ListingFormValues
  submitLabel: string
  submittingLabel: string
  /** Hata fırlatırsa sunucunun alan hataları ilgili alanların altında gösterilir. */
  onSubmit: (values: ListingFormValues) => Promise<void>
  cancelTo: string
  /** Düzenlemede yalnızca organizatörün değiştirebileceği bir not (ör. katılımcılara bildirim). */
  notice?: ReactNode
  /**
   * `create`: yöneticisi olunan aktif kulüpler varsa "Post as official club event" seçimi çıkar.
   * `edit`: kulüp değiştirilemez (backend PATCH'te `clubId` yok); varsa yalnızca rozeti görünür.
   */
  mode?: 'create' | 'edit'
  /** Düzenlenen ilanın kulüp rozeti (yalnızca `edit`). */
  club?: ListingDetail['club']
  /**
   * Dışarıdan doldurma (ör. açıklamadan, US-27). `revision` her değiştiğinde değerler ve uyarılar
   * forma yazılır, eski hatalar temizlenir. Form yeniden kurulmaz: yüklü kategoriler ve harita kalır.
   */
  fill?: ListingFormFill
  /** Form değerleri her değiştiğinde çağrılır (ör. doldurmadan önce mevcut değerleri bilmek için). */
  onValuesChange?: (values: ListingFormValues) => void
  /** Yalnızca `edit`: en az katılımcı sayısının düzenleme kuralları (#171). */
  minParticipantsRules?: MinParticipantsRules
}

export interface ListingFormFill {
  revision: number
  values: ListingFormValues
  /** Alanların altında gösterilecek uyarılar; kullanıcı alanı değiştirince o alanın uyarısı kalkar. */
  notes: ListingFormNotes
}

/** İlan oluşturma ve düzenleme formu (US-09, US-10; FR-10, FR-11, FR-09). */
export default function ListingForm({
  initial,
  submitLabel,
  submittingLabel,
  onSubmit,
  cancelTo,
  notice,
  mode = 'create',
  club = null,
  fill,
  onValuesChange,
  minParticipantsRules,
}: ListingFormProps) {
  const id = useId()
  const formRef = useRef<HTMLFormElement>(null)
  const [errorScrollCount, setErrorScrollCount] = useState(0)
  const [values, setValues] = useState<ListingFormValues>(fill?.values ?? initial)
  const [notes, setNotes] = useState<ListingFormNotes>(fill?.notes ?? {})
  const [errors, setErrors] = useState<ListingFormErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  // Yeni doldurma render sırasında uygulanır: eski değerlerle bir kare bile çizilmez.
  const [filledRevision, setFilledRevision] = useState(fill?.revision)
  if (fill && fill.revision !== filledRevision) {
    setFilledRevision(fill.revision)
    setValues(fill.values)
    setNotes(fill.notes)
    setErrors({})
    setFormError(null)
  }
  const [submitting, setSubmitting] = useState(false)
  const [categories, setCategories] = useState<Category[] | null>(null)
  const [universities, setUniversities] = useState<University[] | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    getCategories()
      .then((items) => active && setCategories(items))
      .catch((error: unknown) => active && setLoadError(errorMessage(error)))
    return () => {
      active = false
    }
  }, [])

  // Yöneticisi olunan kulüpler (FR-16). Yüklenemezse kişisel ilan açmak engellenmez: alan
  // gizlenir; yalnızca kulüp sayfasından (?clubId=) gelinmişse kullanıcıya söylenir.
  const [adminClubs, setAdminClubs] = useState<Club[]>([])
  const [clubError, setClubError] = useState<string | null>(null)
  const preselectedClub = initial.clubId
  // Bağlantıdaki kulüp değişirse (ör. başka kulübün sayfasından gelinirse) form yeniden kurulmaz:
  // yalnızca kulüp seçimi güncellenir, diğer alanlar ve yüklü kategoriler/harita kalır.
  const [shownClub, setShownClub] = useState(preselectedClub)
  if (preselectedClub !== shownClub) {
    setShownClub(preselectedClub)
    setClubError(null)
    setValues((current) => ({
      ...current,
      clubId: preselectedClub,
      ...(!preselectedClub && current.audience === 'club_members' && { audience: 'everyone' }),
    }))
  }
  useEffect(() => {
    if (mode !== 'create') return
    let active = true
    getMyClubs('admin')
      .then((page) => {
        if (!active) return
        setAdminClubs(page.items)
        // Bağlantıdaki kulübün yöneticisi değilse (ya da kulüp aktif değilse) seçim kaldırılır.
        if (preselectedClub && !page.items.some((item) => item.id === preselectedClub)) {
          setValues((current) => ({ ...current, clubId: '' }))
          setClubError('You can post official events only for active clubs you manage.')
        }
      })
      .catch((error: unknown) => {
        if (!active) return
        if (preselectedClub) {
          setValues((current) => ({ ...current, clubId: '' }))
          setClubError(errorMessage(error))
        }
      })
    return () => {
      active = false
    }
  }, [mode, preselectedClub])

  const needsUniversities = values.audience === 'one_university'
  useEffect(() => {
    if (!needsUniversities || universities) return
    let active = true
    getUniversities()
      .then((items) => active && setUniversities(items))
      .catch((error: unknown) => active && setLoadError(errorMessage(error)))
    return () => {
      active = false
    }
  }, [needsUniversities, universities])

  useEffect(() => {
    onValuesChange?.(values)
  }, [values, onValuesChange])

  // Gönderimde hata varsa kullanıcıyı ilk hatalı alana (yoksa üstteki uyarıya) kaydırır.
  useEffect(() => {
    if (errorScrollCount === 0) return
    const form = formRef.current
    if (!form) return
    const target =
      form.querySelector<HTMLElement>('[aria-invalid="true"]') ??
      form.querySelector<HTMLElement>('[role="alert"]')
    if (!target) return
    target.scrollIntoView?.({ behavior: 'smooth', block: 'center' })
    target.focus?.({ preventScroll: true })
  }, [errorScrollCount])

  function update<K extends keyof ListingFormValues>(key: K, value: ListingFormValues[K]) {
    setValues((current) => ({ ...current, [key]: value }))
    const noteKey = NOTE_OF[key] ?? key
    // Başlangıç uyarısı tarih ve saat ikisi de seçilene kadar kalır.
    if (key === 'start') {
      const parts = splitStart(value as string)
      if (!parts.date || !parts.time) return
    }
    setNotes((current) => {
      if (!(noteKey in current)) return current
      const next = { ...current }
      delete next[noteKey]
      return next
    })
  }

  // Kulüp seçimi kalkınca "yalnızca üyeler" geçersizleşir (backend: club_event_required).
  const [audienceReset, setAudienceReset] = useState(false)
  function changeClub(clubId: string) {
    const reset = !clubId && values.audience === 'club_members'
    setValues((current) => ({ ...current, clubId, ...(reset && { audience: 'everyone' }) }))
    setAudienceReset(reset)
  }

  // Oluştururken "Members of this club" yalnızca bir kulüp seçiliyken sunulur. Düzenlemede
  // kulüp ilanının üyelere kısıtlı olup olmadığı değiştirilemez (backend: club_members_fixed).
  const audienceLocked = mode === 'edit' && initial.audience === 'club_members'
  const audienceOptions = (Object.keys(AUDIENCE_LABEL) as ListingFormValues['audience'][]).filter(
    (value) =>
      value !== 'club_members' || audienceLocked || (mode === 'create' && Boolean(values.clubId)),
  )

  function describedBy(field: keyof ListingFormValues, hint = false): string | undefined {
    const ids = [hint ? `${id}-${field}-hint` : null, errors[field] ? `${id}-${field}-error` : null]
    return ids.filter(Boolean).join(' ') || undefined
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const found = validateListing(values, new Date(), minParticipantsRules)
    setErrors(found)
    setFormError(null)
    if (Object.keys(found).length > 0) {
      setFormError('Check the highlighted fields.')
      setErrorScrollCount((count) => count + 1)
      return
    }
    setSubmitting(true)
    try {
      await onSubmit(values)
    } catch (error) {
      setSubmitting(false)
      const fromServer = mapServerErrors(fieldErrorMap(toProblem(error)))
      setErrors(fromServer)
      setFormError(
        Object.keys(fromServer).length > 0 ? 'Check the highlighted fields.' : errorMessage(error),
      )
      setErrorScrollCount((count) => count + 1)
    }
  }

  const fieldId = (field: keyof ListingFormValues) => `${id}-${field}`
  const minimumLocked =
    mode === 'edit' && minParticipantsRules !== undefined && minParticipantsLocked(minParticipantsRules)
  const start = splitStart(values.start)
  // Yalnızca saat eksikse hata saat alanının altında, diğer durumlarda tarih alanının altında.
  const startErrorOnTime = Boolean(start.date) && !start.time

  return (
    <form ref={formRef} onSubmit={handleSubmit} noValidate className="grid gap-5">
      {formError && (
        <Alert tabIndex={-1} className="outline-none focus:ring-2 focus:ring-ring">
          {formError}
        </Alert>
      )}
      {loadError && <Alert>{loadError}</Alert>}
      {clubError && <Alert>{clubError}</Alert>}
      {notice}

      {mode === 'edit' && club && (
        <p role="note" className="rounded-xl border bg-muted px-4 py-3 text-sm">
          Official event of{' '}
          <Link to={`/clubs/${club.id}`} className="font-semibold underline underline-offset-4">
            {club.name}
          </Link>
          . The club cannot be changed.
        </p>
      )}
      {mode === 'create' && adminClubs.length > 0 && (
        <FieldShell
          id={fieldId('clubId')}
          label="Post as official club event"
          error={errors.clubId}
          hint="Optional. The listing gets the club's badge and appears on the club page."
        >
          <select
            id={fieldId('clubId')}
            className={SELECT_CLASS}
            value={values.clubId}
            aria-invalid={errors.clubId ? true : undefined}
            aria-describedby={describedBy('clubId', true)}
            onChange={(event) => changeClub(event.target.value)}
          >
            <option value="">No, a personal listing</option>
            {adminClubs.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </FieldShell>
      )}

      <Noted note={notes.title}>
        <TextField
          label="Title"
          value={values.title}
          maxLength={100}
          hint={notes.title}
          onChange={(event) => update('title', event.target.value)}
          error={errors.title}
        />
      </Noted>

      <Noted note={notes.categoryId}>
        <FieldShell
          id={fieldId('categoryId')}
          label="Category"
          error={errors.categoryId}
          hint={notes.categoryId}
        >
          <select
            id={fieldId('categoryId')}
            className={SELECT_CLASS}
            value={values.categoryId}
            aria-invalid={errors.categoryId ? true : undefined}
            aria-describedby={describedBy('categoryId', Boolean(notes.categoryId))}
            onChange={(event) => update('categoryId', event.target.value)}
          >
            <option value="">Choose…</option>
            {(categories ?? []).map((category) => (
              <option key={category.id} value={category.id}>
                {category.name}
              </option>
            ))}
          </select>
        </FieldShell>
      </Noted>

      <Noted note={notes.description}>
        <FieldShell
          id={fieldId('description')}
          label="Description"
          error={errors.description}
          hint={
            notes.description ??
            `${values.description.trim().length} / ${DESCRIPTION_MAX} characters.`
          }
        >
          <textarea
            id={fieldId('description')}
            rows={5}
            className={TEXTAREA_CLASS}
            value={values.description}
            aria-invalid={errors.description ? true : undefined}
            aria-describedby={describedBy('description', true)}
            onChange={(event) => update('description', event.target.value)}
          />
        </FieldShell>
      </Noted>

      {/* Tarih ve saat ayrı: biri belli, diğeri değilken de (ör. açıklamadan gelen tarih) tutulabilsin. */}
      <Noted note={notes.start}>
        <div className="grid gap-5 sm:grid-cols-2">
          <TextField
            label="Date"
            type="date"
            min={nowInIstanbul().slice(0, 10)}
            value={start.date}
            hint={startErrorOnTime ? undefined : notes.start}
            onChange={(event) => update('start', joinStart(event.target.value, start.time))}
            error={startErrorOnTime ? undefined : errors.start}
          />
          <TextField
            label="Start time (Istanbul)"
            type="time"
            value={start.time}
            hint={startErrorOnTime ? notes.start : undefined}
            onChange={(event) => update('start', joinStart(start.date, event.target.value))}
            error={startErrorOnTime ? errors.start : undefined}
          />
        </div>
      </Noted>

      <div className="grid gap-5 sm:grid-cols-2">
        <Noted note={notes.durationMinutes}>
          <TextField
            label="Duration (minutes)"
            type="number"
            inputMode="numeric"
            min={DURATION_MIN}
            max={DURATION_MAX}
            hint={notes.durationMinutes}
            value={values.durationMinutes}
            onChange={(event) => update('durationMinutes', event.target.value)}
            error={errors.durationMinutes}
          />
        </Noted>
        <Noted note={notes.capacity}>
          <TextField
            label="Capacity"
            type="number"
            inputMode="numeric"
            min={CAPACITY_MIN}
            max={CAPACITY_MAX}
            hint={notes.capacity ? `${notes.capacity} Including you.` : 'Including you.'}
            value={values.capacity}
            onChange={(event) => update('capacity', event.target.value)}
            error={errors.capacity}
          />
        </Noted>
      </div>

      {/* #171: boş bırakılırsa kural yok. Düzenlemede başlangıca 3 saatten az kala değiştirilemez. */}
      <TextField
        label="Minimum participants (optional)"
        type="number"
        inputMode="numeric"
        min={CAPACITY_MIN}
        max={Number(values.capacity) || CAPACITY_MAX}
        hint={
          minimumLocked
            ? 'It can no longer be changed: the activity starts in less than 3 hours.'
            : 'Including you. If fewer people have joined 3 hours before the start, the activity is cancelled automatically.'
        }
        value={values.minParticipants}
        readOnly={minimumLocked}
        aria-readonly={minimumLocked || undefined}
        onChange={(event) => update('minParticipants', event.target.value)}
        error={errors.minParticipants}
      />

      <Noted note={notes.difficulty}>
        <FieldShell
          id={fieldId('difficulty')}
          label="Difficulty"
          error={errors.difficulty}
          hint={notes.difficulty}
        >
          <select
            id={fieldId('difficulty')}
            className={SELECT_CLASS}
            value={values.difficulty}
            aria-invalid={errors.difficulty ? true : undefined}
            aria-describedby={describedBy('difficulty', Boolean(notes.difficulty))}
            onChange={(event) =>
              update('difficulty', event.target.value as ListingFormValues['difficulty'])
            }
          >
            {Object.entries(DIFFICULTY_LABEL).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </FieldShell>
      </Noted>

      <FieldShell
        id={fieldId('requirements')}
        label="Requirements"
        error={errors.requirements}
        hint={`Optional. Equipment, fitness or anything people should bring. Up to ${REQUIREMENTS_MAX} characters.`}
      >
        <textarea
          id={fieldId('requirements')}
          rows={2}
          className={TEXTAREA_CLASS}
          value={values.requirements}
          aria-invalid={errors.requirements ? true : undefined}
          aria-describedby={describedBy('requirements', true)}
          onChange={(event) => update('requirements', event.target.value)}
        />
      </FieldShell>

      <Noted note={notes.costType}>
        <fieldset
          className="grid gap-3"
          aria-describedby={notes.costType ? `${id}-cost-note` : undefined}
        >
          <legend className="mb-1 text-sm font-medium">Cost</legend>
          {notes.costType && (
            <p id={`${id}-cost-note`} className="text-xs text-muted-foreground">
              {notes.costType}
            </p>
          )}
          <div className="flex flex-wrap gap-4 text-sm">
            <label className="flex items-center gap-2">
              <input
                type="radio"
                name={`${id}-cost`}
                checked={values.costType === 'free'}
                onChange={() => update('costType', 'free')}
              />
              Free
            </label>
            <label className="flex items-center gap-2">
              <input
                type="radio"
                name={`${id}-cost`}
                checked={values.costType === 'estimated'}
                onChange={() => update('costType', 'estimated')}
              />
              Estimated cost per person
            </label>
          </div>
          {values.costType === 'estimated' && (
            <TextField
              label="Amount per person (TRY)"
              inputMode="decimal"
              value={values.costAmount}
              onChange={(event) => update('costAmount', event.target.value)}
              error={errors.costAmount}
            />
          )}
        </fieldset>
      </Noted>

      <fieldset className="grid gap-3">
        <legend className="mb-1 text-sm font-medium">Joining</legend>
        {Object.entries(JOIN_MODE_LABEL).map(([value, label]) => (
          <label key={value} className="flex items-center gap-2 text-sm">
            <input
              type="radio"
              name={`${id}-join`}
              checked={values.joinMode === value}
              onChange={() => update('joinMode', value as ListingFormValues['joinMode'])}
            />
            {label}
          </label>
        ))}
      </fieldset>

      <FieldShell
        id={fieldId('audience')}
        label="Who can join"
        error={errors.audience}
        hint={
          audienceLocked
            ? 'Whether an event is limited to club members cannot be changed after publishing.'
            : audienceReset
              ? 'Only official club events can be limited to club members, so this was set back to Everyone.'
              : undefined
        }
      >
        <select
          id={fieldId('audience')}
          className={SELECT_CLASS}
          value={values.audience}
          disabled={audienceLocked}
          aria-invalid={errors.audience ? true : undefined}
          aria-describedby={describedBy('audience', audienceLocked || audienceReset)}
          onChange={(event) => {
            setAudienceReset(false)
            update('audience', event.target.value as ListingFormValues['audience'])
          }}
        >
          {audienceOptions.map((value) => (
            <option key={value} value={value}>
              {AUDIENCE_LABEL[value]}
            </option>
          ))}
        </select>
      </FieldShell>
      {values.audience === 'one_university' && (
        <FieldShell id={fieldId('universityId')} label="University" error={errors.universityId}>
          <select
            id={fieldId('universityId')}
            className={SELECT_CLASS}
            value={values.universityId}
            aria-invalid={errors.universityId ? true : undefined}
            aria-describedby={describedBy('universityId')}
            onChange={(event) => update('universityId', event.target.value)}
          >
            <option value="">Choose…</option>
            {(universities ?? []).map((university) => (
              <option key={university.id} value={university.id}>
                {university.name}
              </option>
            ))}
          </select>
        </FieldShell>
      )}

      <fieldset className="grid gap-3">
        <legend className="mb-1 text-sm font-medium">Meeting point</legend>
        <p className="text-xs text-muted-foreground">
          Click on the map to place the exact meeting point. Only you and approved participants
          see it; others see the district.
        </p>
        <Noted note={notes.point}>
          {notes.point && <p className="text-sm font-medium">{notes.point}</p>}
          <div
            aria-invalid={errors.point ? true : undefined}
            tabIndex={errors.point ? -1 : undefined}
            className="outline-none"
          >
            <Suspense
              fallback={<div className="h-72 rounded-xl border bg-muted" aria-label="Loading map" />}
            >
              <LocationPicker
                value={values.point}
                onChange={(point) => update('point', point)}
                invalid={Boolean(errors.point)}
              />
            </Suspense>
          </div>
        </Noted>
        {values.point && (
          <p className="text-xs text-muted-foreground">
            Selected: {values.point.lat.toFixed(5)}, {values.point.lng.toFixed(5)}
          </p>
        )}
        {errors.point && <p className="text-xs text-primary">{errors.point}</p>}
        <Noted note={notes.address}>
          <TextField
            label="Meeting point description"
            placeholder="e.g. Neşet Suyu entrance, Bahçeköy"
            maxLength={ADDRESS_MAX}
            hint={notes.address}
            value={values.address}
            onChange={(event) => update('address', event.target.value)}
            error={errors.address}
          />
        </Noted>
      </fieldset>

      <div className="flex flex-wrap gap-3">
        <Button type="submit" size="lg" disabled={submitting}>
          {submitting ? submittingLabel : submitLabel}
        </Button>
        <Button asChild variant="outline" size="lg">
          <Link to={cancelTo}>Cancel</Link>
        </Button>
      </div>
    </form>
  )
}
