import { lazy, Suspense, useEffect, useId, useState, type FormEvent, type ReactNode } from 'react'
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
  mapServerErrors,
  nowInIstanbul,
  REQUIREMENTS_MAX,
  validateListing,
  type ListingFormErrors,
  type ListingFormValues,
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
}: ListingFormProps) {
  const id = useId()
  const [values, setValues] = useState<ListingFormValues>(initial)
  const [errors, setErrors] = useState<ListingFormErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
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
  const preselectedClub = initial.clubId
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
          setLoadError('You can post official events only for active clubs you manage.')
        }
      })
      .catch((error: unknown) => {
        if (!active) return
        if (preselectedClub) {
          setValues((current) => ({ ...current, clubId: '' }))
          setLoadError(errorMessage(error))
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

  function update<K extends keyof ListingFormValues>(key: K, value: ListingFormValues[K]) {
    setValues((current) => ({ ...current, [key]: value }))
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
    const found = validateListing(values)
    setErrors(found)
    setFormError(null)
    if (Object.keys(found).length > 0) {
      setFormError('Check the highlighted fields.')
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
    }
  }

  const fieldId = (field: keyof ListingFormValues) => `${id}-${field}`

  return (
    <form onSubmit={handleSubmit} noValidate className="grid gap-5">
      {formError && <Alert>{formError}</Alert>}
      {loadError && <Alert>{loadError}</Alert>}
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

      <TextField
        label="Title"
        value={values.title}
        maxLength={100}
        onChange={(event) => update('title', event.target.value)}
        error={errors.title}
      />

      <FieldShell id={fieldId('categoryId')} label="Category" error={errors.categoryId}>
        <select
          id={fieldId('categoryId')}
          className={SELECT_CLASS}
          value={values.categoryId}
          aria-invalid={errors.categoryId ? true : undefined}
          aria-describedby={describedBy('categoryId')}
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

      <FieldShell
        id={fieldId('description')}
        label="Description"
        error={errors.description}
        hint={`${values.description.trim().length} / ${DESCRIPTION_MAX} characters.`}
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

      <div className="grid gap-5 sm:grid-cols-2">
        <TextField
          label="Start (Istanbul time)"
          type="datetime-local"
          min={nowInIstanbul()}
          value={values.start}
          onChange={(event) => update('start', event.target.value)}
          error={errors.start}
        />
        <TextField
          label="Duration (minutes)"
          type="number"
          inputMode="numeric"
          min={DURATION_MIN}
          max={DURATION_MAX}
          value={values.durationMinutes}
          onChange={(event) => update('durationMinutes', event.target.value)}
          error={errors.durationMinutes}
        />
      </div>

      <div className="grid gap-5 sm:grid-cols-2">
        <TextField
          label="Capacity"
          type="number"
          inputMode="numeric"
          min={CAPACITY_MIN}
          max={CAPACITY_MAX}
          hint="Including you."
          value={values.capacity}
          onChange={(event) => update('capacity', event.target.value)}
          error={errors.capacity}
        />
        <FieldShell id={fieldId('difficulty')} label="Difficulty" error={errors.difficulty}>
          <select
            id={fieldId('difficulty')}
            className={SELECT_CLASS}
            value={values.difficulty}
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
      </div>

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

      <fieldset className="grid gap-3">
        <legend className="mb-1 text-sm font-medium">Cost</legend>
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
        <Suspense
          fallback={<div className="h-72 rounded-xl border bg-muted" aria-label="Loading map" />}
        >
          <LocationPicker
            value={values.point}
            onChange={(point) => update('point', point)}
            invalid={Boolean(errors.point)}
          />
        </Suspense>
        {values.point && (
          <p className="text-xs text-muted-foreground">
            Selected: {values.point.lat.toFixed(5)}, {values.point.lng.toFixed(5)}
          </p>
        )}
        {errors.point && <p className="text-xs text-primary">{errors.point}</p>}
        <TextField
          label="Meeting point description"
          placeholder="e.g. Neşet Suyu entrance, Bahçeköy"
          maxLength={ADDRESS_MAX}
          value={values.address}
          onChange={(event) => update('address', event.target.value)}
          error={errors.address}
        />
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
