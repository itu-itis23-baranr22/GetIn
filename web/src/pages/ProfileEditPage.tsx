import { Plus, X } from 'lucide-react'
import { useEffect, useId, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import TextField from '@/components/TextField'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  getCategories,
  updateMe,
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
    photoUrl: user.photoUrl ?? '',
    interests: user.interests.map(({ categoryId, experienceLevel }) => ({
      categoryId,
      experienceLevel,
    })),
  }
}

/** Yalnızca değişen alanları içeren `PATCH /users/me` gövdesi; boş bio/fotoğraf null olarak gider. */
function buildPatch(initial: ProfileValues, values: ProfileValues): UpdateProfileInput {
  const patch: UpdateProfileInput = {}
  if (values.displayName.trim() !== initial.displayName) patch.displayName = values.displayName.trim()
  if (values.bio.trim() !== initial.bio.trim()) patch.bio = values.bio.trim() || null
  if (values.photoUrl.trim() !== initial.photoUrl) patch.photoUrl = values.photoUrl.trim() || null
  if (JSON.stringify(values.interests) !== JSON.stringify(initial.interests)) {
    patch.interests = values.interests.map((interest) => ({
      categoryId: interest.categoryId,
      experienceLevel: interest.experienceLevel as ExperienceLevel,
    }))
  }
  return patch
}

export default function ProfileEditPage() {
  const { user, updateUser } = useAuth()
  const navigate = useNavigate()
  const bioId = useId()
  // Form açıldığındaki değerler: hangi alanların değiştiğini bulmak için.
  const [initial] = useState<ProfileValues | null>(() => (user ? toValues(user) : null))
  const [values, setValues] = useState<ProfileValues | null>(initial)
  const [categories, setCategories] = useState<Category[] | null>(null)
  const [categoriesError, setCategoriesError] = useState<string | null>(null)
  const [errors, setErrors] = useState<ProfileErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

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

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const found = validateProfile(current)
    setErrors(found)
    setFormError(null)
    if (Object.keys(found).length > 0) return

    const patch = buildPatch(initial!, current)
    if (Object.keys(patch).length === 0) {
      navigate('/profile')
      return
    }

    setSubmitting(true)
    try {
      const saved = await updateMe(patch)
      // Yalnızca bu ekranın sahip olduğu alanlar birleştirilir: yanıt gelene kadar doğrulama durumu gibi
      // başka alanlar değiştiyse eski bir görüntü onları ezmesin; hesap değiştiyse hiçbir şey yazılmaz.
      updateUser((current) =>
        current.id === saved.id
          ? {
              ...current,
              displayName: saved.displayName,
              photoUrl: saved.photoUrl,
              bio: saved.bio,
              bioStatus: saved.bioStatus,
              interests: saved.interests,
            }
          : current,
      )
      navigate('/profile')
    } catch (error) {
      setSubmitting(false)
      const fromServer = fieldErrorMap(toProblem(error))
      if (Object.keys(fromServer).length > 0) {
        // Alt yollar ("interests[0].experienceLevel") ilgili alanın altında gösterilir.
        const mapped: ProfileErrors = {}
        for (const [field, message] of Object.entries(fromServer)) {
          const key = field.split(/[.[]/)[0] as keyof ProfileValues
          if (!(key in mapped)) mapped[key] = message
        }
        setErrors(mapped)
      } else {
        setFormError(errorMessage(error))
      }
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
        {formError && <Alert>{formError}</Alert>}
        <TextField
          label="Display name"
          autoComplete="nickname"
          value={current.displayName}
          onChange={(event) => update('displayName', event.target.value)}
          error={errors.displayName}
        />
        <TextField
          label="Photo link"
          type="url"
          autoComplete="off"
          placeholder="https://…"
          hint="Optional. A link to an image (http or https)."
          value={current.photoUrl}
          onChange={(event) => update('photoUrl', event.target.value)}
          error={errors.photoUrl}
        />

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
