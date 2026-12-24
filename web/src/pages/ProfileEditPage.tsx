import { Plus, X } from 'lucide-react'
import { useEffect, useId, useRef, useState, type ChangeEvent, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import Avatar from '@/components/Avatar'
import TextField from '@/components/TextField'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  deletePhoto,
  getCategories,
  updateMe,
  uploadPhoto,
  type Category,
  type CurrentUser,
  type ExperienceLevel,
  type UpdateProfileInput,
} from '@/lib/auth-api'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'
import { EXPERIENCE_LEVELS, LEVEL_LABEL } from '@/lib/profile'
import {
  MAX_BIO_LENGTH,
  MAX_INTERESTS,
  PHOTO_TYPES,
  validatePhoto,
  validateProfile,
  type ProfileErrors,
  type ProfileValues,
} from '@/lib/validation'

const SELECT_CLASS =
  'h-11 w-full rounded-xl border bg-card px-3 text-sm text-card-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring'

function toValues(user: CurrentUser): ProfileValues {
  return {
    displayName: user.displayName,
    bio: user.bio ?? '',
    interests: user.interests.map(({ categoryId, experienceLevel }) => ({
      categoryId,
      experienceLevel,
    })),
  }
}

/** Yalnızca değişen alanları içeren `PATCH /users/me` gövdesi; boş bio null olarak gider. */
function buildPatch(initial: ProfileValues, values: ProfileValues): UpdateProfileInput {
  const patch: UpdateProfileInput = {}
  if (values.displayName.trim() !== initial.displayName) patch.displayName = values.displayName.trim()
  if (values.bio.trim() !== initial.bio.trim()) patch.bio = values.bio.trim() || null
  if (JSON.stringify(values.interests) !== JSON.stringify(initial.interests)) {
    patch.interests = values.interests.map((interest) => ({
      categoryId: interest.categoryId,
      experienceLevel: interest.experienceLevel as ExperienceLevel,
    }))
  }
  return patch
}

/**
 * Fotoğraf değişikliği "Save"e basılınca uygulanır (#167): yeni dosya yüklenir ya da fotoğraf silinir.
 * "Cancel" hiçbir şeyi göndermez.
 */
type PhotoChange = { kind: 'keep' } | { kind: 'upload'; file: File; preview: string } | { kind: 'remove' }

export default function ProfileEditPage() {
  const { user, updateUser } = useAuth()
  const navigate = useNavigate()
  const bioId = useId()
  const photoId = useId()
  const photoInput = useRef<HTMLInputElement>(null)
  // Son kaydedilen değerler: hangi alanların değiştiğini bulmak için. Kısmi başarıda güncellenir ki
  // tekrar kaydederken kaydedilmiş alanlar yeniden gönderilmesin.
  const [initial, setInitial] = useState<ProfileValues | null>(() => (user ? toValues(user) : null))
  const [photo, setPhoto] = useState<PhotoChange>({ kind: 'keep' })
  const [photoError, setPhotoError] = useState<string | null>(null)
  const [savedNote, setSavedNote] = useState<string | null>(null)
  const [values, setValues] = useState<ProfileValues | null>(initial)
  const [categories, setCategories] = useState<Category[] | null>(null)
  const [categoriesError, setCategoriesError] = useState<string | null>(null)
  const [errors, setErrors] = useState<ProfileErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  // Önizleme adresi değişince ya da sayfadan çıkınca eskisi bırakılır.
  const preview = photo.kind === 'upload' ? photo.preview : null
  useEffect(() => {
    if (!preview) return
    return () => URL.revokeObjectURL(preview)
  }, [preview])

  useEffect(() => {
    let active = true
    getCategories()
      .then((items) => active && setCategories(items))
      .catch((error: unknown) => active && setCategoriesError(errorMessage(error)))
    return () => {
      active = false
    }
  }, [])

  if (!user || !initial || !values) return null
  const current = values

  function update<K extends keyof ProfileValues>(key: K, value: ProfileValues[K]) {
    setValues({ ...current, [key]: value })
  }

  function setInterest(index: number, change: Partial<ProfileValues['interests'][number]>) {
    update(
      'interests',
      current.interests.map((interest, i) => (i === index ? { ...interest, ...change } : interest)),
    )
  }

  function clearPhotoInput() {
    if (photoInput.current) photoInput.current.value = ''
  }

  function choosePhoto(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (!file) return
    const invalid = validatePhoto(file)
    setPhotoError(invalid)
    setSavedNote(null)
    if (invalid) {
      clearPhotoInput()
      return
    }
    setPhoto({ kind: 'upload', file, preview: URL.createObjectURL(file) })
  }

  function resetPhoto() {
    setPhoto({ kind: 'keep' })
    setPhotoError(null)
    clearPhotoInput()
  }

  /** Sunucunun alan hatalarını formdaki alanlara dağıtır; alan hatası yoksa false. */
  function showFieldErrors(error: unknown): boolean {
    const fromServer = fieldErrorMap(toProblem(error))
    if (Object.keys(fromServer).length === 0) return false
    // Alt yollar ("interests[0].experienceLevel") ilgili alanın altında gösterilir.
    const mapped: ProfileErrors = {}
    for (const [field, message] of Object.entries(fromServer)) {
      const key = field.split(/[.[]/)[0] as keyof ProfileValues
      if (!(key in mapped)) mapped[key] = message
    }
    setErrors(mapped)
    return true
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const found = validateProfile(current)
    setErrors(found)
    setFormError(null)
    setSavedNote(null)
    if (Object.keys(found).length > 0) return

    const patch = buildPatch(initial!, current)
    const hasPatch = Object.keys(patch).length > 0
    if (!hasPatch && photo.kind === 'keep') {
      navigate('/profile')
      return
    }

    setSubmitting(true)
    setPhotoError(null)
    const userId = user!.id
    let detailsSaved = false
    let detailsFailed = false
    let photoSaved = false
    let photoFailed = false

    if (hasPatch) {
      try {
        const saved = await updateMe(patch)
        // Yalnızca bu ekranın sahip olduğu alanlar birleştirilir: yanıt gelene kadar doğrulama durumu gibi
        // başka alanlar değiştiyse eski bir görüntü onları ezmesin; hesap değiştiyse hiçbir şey yazılmaz.
        updateUser((prev) =>
          prev.id === saved.id
            ? {
                ...prev,
                displayName: saved.displayName,
                bio: saved.bio,
                bioStatus: saved.bioStatus,
                interests: saved.interests,
              }
            : prev,
        )
        // Gönderilen değerler yeni temel olur (sunucunun sıralamasına göre değil): tekrar kaydederken
        // yalnızca hâlâ değişmiş alanlar gider.
        if (saved.id === userId) setInitial({ ...current, displayName: current.displayName.trim() })
        detailsSaved = true
      } catch (error) {
        detailsFailed = true
        if (!showFieldErrors(error)) setFormError(errorMessage(error))
      }
    }

    if (photo.kind !== 'keep') {
      try {
        if (photo.kind === 'upload') {
          const saved = await uploadPhoto(photo.file)
          updateUser((prev) => (prev.id === saved.id ? { ...prev, photoUrl: saved.photoUrl } : prev))
        } else {
          await deletePhoto()
          updateUser((prev) => (prev.id === userId ? { ...prev, photoUrl: null } : prev))
        }
        // Kaydedilen fotoğraf, tekrar kaydederken yeniden yüklenmez.
        setPhoto({ kind: 'keep' })
        clearPhotoInput()
        photoSaved = true
      } catch (error) {
        photoFailed = true
        setPhotoError(fieldErrorMap(toProblem(error)).file ?? errorMessage(error))
      }
    }

    if (!detailsFailed && !photoFailed) {
      navigate('/profile')
      return
    }
    setSubmitting(false)
    if (photoSaved && detailsFailed) {
      setSavedNote('Your photo was saved. Your other changes were not saved: fix them and save again.')
    } else if (detailsSaved && photoFailed) {
      setSavedNote('Your profile details were saved. Your photo was not saved: see the message under the photo.')
    }
  }

  // Kategori listesi gelmediyse mevcut seçimler adlarıyla yine de görünür.
  const options: { id: string; name: string }[] =
    categories ?? user.interests.map((item) => ({ id: item.categoryId, name: item.categoryName }))

  return (
    <section className="mx-auto grid w-full max-w-2xl gap-6 py-12 md:py-20">
      <div className="grid gap-2">
        <h1 className="font-display text-4xl font-bold tracking-tight">Edit profile</h1>
        <p className="text-muted-foreground">Other members see your name, photo, bio and interests.</p>
      </div>

      <form onSubmit={handleSubmit} noValidate className="grid gap-5">
        {savedNote && (
          <p role="status" className="rounded-xl bg-muted px-4 py-3 text-sm font-semibold">
            {savedNote}
          </p>
        )}
        {formError && <Alert>{formError}</Alert>}
        <TextField
          label="Display name"
          autoComplete="nickname"
          value={current.displayName}
          onChange={(event) => update('displayName', event.target.value)}
          error={errors.displayName}
        />
        <div className="grid gap-2">
          <span className="text-sm font-medium">Photo</span>
          <div className="flex flex-wrap items-center gap-4">
            {/* Önizleme, kaydedilen fotoğraf (eski dış bağlantılar dahil) ya da baş harfler. */}
            <Avatar
              name={current.displayName.trim() || user.displayName}
              photoUrl={photo.kind === 'upload' ? photo.preview : photo.kind === 'remove' ? null : user.photoUrl}
            />
            <div className="grid min-w-0 flex-1 gap-1.5">
              <label htmlFor={photoId} className="text-sm font-medium">
                {user.photoUrl ? 'Choose a new photo' : 'Choose a photo'}
              </label>
              <input
                ref={photoInput}
                id={photoId}
                type="file"
                accept={PHOTO_TYPES.join(',')}
                onChange={choosePhoto}
                aria-invalid={photoError ? true : undefined}
                aria-describedby={`${photoId}-hint${photoError ? ` ${photoId}-error` : ''}`}
                className="w-full max-w-full text-sm text-muted-foreground file:mr-3 file:rounded-full file:border file:bg-card file:px-4 file:py-2 file:text-sm file:font-semibold file:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background rounded-full"
              />
              <p id={`${photoId}-hint`} className="text-xs text-muted-foreground">
                JPG or PNG, up to 5 MB.{' '}
                {photo.kind === 'upload' && 'The new photo is uploaded when you save.'}
                {photo.kind === 'remove' && 'Your photo will be removed when you save.'}
              </p>
              {photoError && (
                <p id={`${photoId}-error`} className="text-xs text-primary">
                  {photoError}
                </p>
              )}
              <div className="flex flex-wrap gap-2">
                {photo.kind === 'keep' && user.photoUrl && (
                  <Button type="button" variant="outline" size="sm" onClick={() => setPhoto({ kind: 'remove' })}>
                    Remove photo
                  </Button>
                )}
                {photo.kind === 'upload' && (
                  <Button type="button" variant="outline" size="sm" onClick={resetPhoto}>
                    Don’t use this photo
                  </Button>
                )}
                {photo.kind === 'remove' && (
                  <Button type="button" variant="outline" size="sm" onClick={resetPhoto}>
                    Keep photo
                  </Button>
                )}
              </div>
            </div>
          </div>
        </div>

        <div className="grid gap-1.5">
          <label htmlFor={bioId} className="text-sm font-medium">
            Bio
          </label>
          <textarea
            id={bioId}
            rows={4}
            value={current.bio}
            onChange={(event) => update('bio', event.target.value)}
            aria-invalid={errors.bio ? true : undefined}
            aria-describedby={`${bioId}-hint`}
            className="w-full rounded-xl border bg-card px-4 py-3 text-sm text-card-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring aria-invalid:border-primary"
          />
          <p id={`${bioId}-hint`} className="text-xs text-muted-foreground">
            {current.bio.trim().length} / {MAX_BIO_LENGTH} characters. Optional.
          </p>
          {errors.bio && <p className="text-xs text-primary">{errors.bio}</p>}
          {user.bioStatus === 'removed' && (
            <p className="text-xs text-muted-foreground">
              Your previous bio was removed by a moderator. You can write a new one.
            </p>
          )}
          {user.bioStatus === 'under_review' && (
            <p className="text-xs text-muted-foreground">
              Your current bio is under review and is not shown to other members for now.
            </p>
          )}
        </div>

        <fieldset className="grid gap-3">
          <legend className="mb-1 text-sm font-medium">Interests</legend>
          {categoriesError && <Alert>{categoriesError}</Alert>}
          {current.interests.map((interest, index) => (
            <div key={index} className="grid grid-cols-[1fr_1fr_auto] items-end gap-2">
              <div className="grid gap-1">
                <label htmlFor={`category-${index}`} className="text-xs text-muted-foreground">
                  Category
                </label>
                <select
                  id={`category-${index}`}
                  className={SELECT_CLASS}
                  value={interest.categoryId}
                  onChange={(event) => setInterest(index, { categoryId: event.target.value })}
                >
                  <option value="">Choose…</option>
                  {options.map((category) => (
                    <option key={category.id} value={category.id}>
                      {category.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="grid gap-1">
                <label htmlFor={`level-${index}`} className="text-xs text-muted-foreground">
                  Level
                </label>
                <select
                  id={`level-${index}`}
                  className={SELECT_CLASS}
                  value={interest.experienceLevel}
                  onChange={(event) => setInterest(index, { experienceLevel: event.target.value })}
                >
                  {EXPERIENCE_LEVELS.map((level) => (
                    <option key={level} value={level}>
                      {LEVEL_LABEL[level]}
                    </option>
                  ))}
                </select>
              </div>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label={`Remove interest ${index + 1}`}
                onClick={() =>
                  update(
                    'interests',
                    current.interests.filter((_, i) => i !== index),
                  )
                }
              >
                <X aria-hidden />
              </Button>
            </div>
          ))}
          {errors.interests && <p className="text-xs text-primary">{errors.interests}</p>}
          <div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() =>
                update('interests', [
                  ...current.interests,
                  { categoryId: '', experienceLevel: 'beginner' },
                ])
              }
              disabled={current.interests.length >= MAX_INTERESTS}
            >
              <Plus aria-hidden /> Add interest
            </Button>
          </div>
        </fieldset>

        <div className="flex flex-wrap gap-3">
          <Button type="submit" size="lg" disabled={submitting}>
            {submitting ? 'Saving…' : 'Save changes'}
          </Button>
          <Button asChild variant="outline" size="lg">
            <Link to="/profile">Cancel</Link>
          </Button>
        </div>
      </form>
    </section>
  )
}
