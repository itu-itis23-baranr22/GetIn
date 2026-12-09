import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import {
  CLUB_DESCRIPTION_MAX,
  CLUB_DESCRIPTION_MIN,
  CLUB_NAME_MAX,
  CLUB_NAME_MIN,
  requestClub,
} from '@/lib/club-api'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'

/** Okul e-postası doğrulama sayfası; rota #107'de (feature/39-web-student-verification). */
const VERIFY_PATH = '/profile/verify'

function VerificationRequired() {
  return (
    <div className="grid justify-items-start gap-3 rounded-card border bg-card p-6 text-card-foreground">
      <h2 className="font-display text-2xl font-bold">Verification required</h2>
      <p className="text-sm">
        Only verified students can request a club account. Verify your school email address first;
        the club will belong to the university you are verified at.
      </p>
      <Button asChild>
        <Link to={VERIFY_PATH}>Verify your school email</Link>
      </Button>
    </div>
  )
}

/** Kulüp hesabı isteği (US-13, FR-14.1): yalnızca doğrulanmış öğrenci; kulüp onaya kadar gizli. */
export default function NewClubPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [error, setError] = useState<string | null>(null)
  const [needsVerification, setNeedsVerification] = useState(false)
  const [busy, setBusy] = useState(false)
  const university = user?.verifiedStudent

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!university) return
    const errors: Record<string, string> = {}
    const trimmedName = name.trim()
    const trimmedDescription = description.trim()
    if (trimmedName.length < CLUB_NAME_MIN) errors.name = `Use at least ${CLUB_NAME_MIN} characters.`
    if (trimmedDescription.length < CLUB_DESCRIPTION_MIN) {
      errors.description = `Use at least ${CLUB_DESCRIPTION_MIN} characters.`
    }
    setFieldErrors(errors)
    setError(null)
    if (Object.keys(errors).length > 0) return

    setBusy(true)
    try {
      const club = await requestClub({
        name: trimmedName,
        universityId: university.universityId,
        description: trimmedDescription,
      })
      navigate(`/clubs/${club.id}`)
      return
    } catch (caught) {
      const problem = toProblem(caught)
      const fields = fieldErrorMap(problem)
      if (problem?.code === 'NOT_VERIFIED_STUDENT') setNeedsVerification(true)
      else if (fields.name || fields.description) setFieldErrors(fields)
      else setError(fields.universityId ?? errorMessage(caught))
    }
    setBusy(false)
  }

  return (
    <section className="mx-auto grid w-full max-w-2xl gap-6 py-12">
      <div className="grid gap-1">
        <h1 className="font-display text-4xl font-bold tracking-tight">Request a club</h1>
        <p className="text-muted-foreground">
          Moderators review every request. The club is not visible to others until it is approved,
          and you become its first administrator.
        </p>
      </div>

      {!university || needsVerification ? (
        <VerificationRequired />
      ) : (
        <form noValidate onSubmit={handleSubmit} className="grid gap-4 rounded-card border bg-card p-6 text-card-foreground">
          <p className="text-sm">
            <span className="font-semibold">University:</span> {university.universityName}
          </p>
          <label className="grid gap-1.5 text-sm font-semibold">
            Club name
            <Input
              value={name}
              maxLength={CLUB_NAME_MAX}
              aria-invalid={Boolean(fieldErrors.name)}
              onChange={(event) => setName(event.target.value)}
            />
            {fieldErrors.name && <span className="text-xs text-primary">{fieldErrors.name}</span>}
          </label>
          <label className="grid gap-1.5 text-sm font-semibold">
            Description
            <Textarea
              rows={5}
              value={description}
              maxLength={CLUB_DESCRIPTION_MAX}
              aria-invalid={Boolean(fieldErrors.description)}
              onChange={(event) => setDescription(event.target.value)}
            />
            <span className="text-xs font-normal text-muted-foreground">
              {description.trim().length}/{CLUB_DESCRIPTION_MAX} characters
            </span>
            {fieldErrors.description && <span className="text-xs text-primary">{fieldErrors.description}</span>}
          </label>
          {error && <Alert>{error}</Alert>}
          <Button type="submit" disabled={busy} className="justify-self-start">
            Send request
          </Button>
        </form>
      )}
    </section>
  )
}
