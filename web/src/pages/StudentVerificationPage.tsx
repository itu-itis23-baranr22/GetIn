import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import TextField from '@/components/TextField'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { getMe, requestStudentVerification } from '@/lib/auth-api'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'
import { validateStudentEmail } from '@/lib/validation'

function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString('en-GB', {
    day: 'numeric',
    month: 'long',
    hour: '2-digit',
    minute: '2-digit',
  })
}

/** `candidate` bekleyen linkten daha yeni mi? (Sunucu her yeni link için daha geç bir son kullanma zamanı verir.) */
function isNewerLink(
  candidate: { expiresAt: string },
  pending: { expiresAt: string } | null,
): boolean {
  return !pending || Date.parse(candidate.expiresAt) > Date.parse(pending.expiresAt)
}

/** Okul e-postasını doğrulatma ekranı (US-07): form, bekleyen link ve doğrulanmış durumları. */
export default function StudentVerificationPage() {
  const { user, updateUser } = useAuth()
  const [email, setEmail] = useState(user?.pendingStudentVerification?.email ?? '')
  const [error, setError] = useState<string | undefined>()
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [justSent, setJustSent] = useState(false)
  if (!user) return null

  const pending = user.pendingStudentVerification

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const found = validateStudentEmail(email)
    setError(found.email)
    setFormError(null)
    setJustSent(false)
    if (found.email) return

    setSubmitting(true)
    const startedFor = user!.id
    try {
      const result = await requestStudentVerification(email.trim())
      // Yanıt gelene kadar çıkış yapılıp başka hesapla girildiyse o hesabın profiline dokunulmaz.
      // Başka bir istek (ör. formdan çıkıp başka adresle yapılan) daha yeni bir link oluşturduysa,
      // bu geç gelen yanıt onu eski adrese çevirmesin: sunucu yalnızca en son linki geçerli tutar.
      updateUser((current) =>
        current.id === startedFor && isNewerLink(result, current.pendingStudentVerification)
          ? { ...current, pendingStudentVerification: result }
          : current,
      )
      setJustSent(true)
    } catch (caught) {
      const problem = toProblem(caught)
      const fromServer = fieldErrorMap(problem)
      if (problem?.code === 'ALREADY_EXISTS') {
        // Hesap sunucuda zaten doğrulanmış (ör. başka sekmede); önbellekteki kullanıcıyı yenile,
        // böylece form yerine doğrulanmış durum görünür.
        try {
          updateUser(await getMe())
        } catch {
          setFormError(errorMessage(caught))
        }
      } else if (problem?.code === 'UNRECOGNISED_DOMAIN' || problem?.code === 'STUDENT_EMAIL_ALREADY_USED') {
        setError(problem.detail ?? errorMessage(caught))
      } else if (fromServer.email) {
        setError(fromServer.email)
      } else {
        setFormError(errorMessage(caught))
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="mx-auto grid w-full max-w-md gap-6 py-12 md:py-20">
      <div className="grid gap-2">
        <h1 className="font-display text-4xl font-bold tracking-tight">Verify your student status</h1>
        <p className="text-muted-foreground">
          Confirm your university email address to get the verified student badge on your profile
          and listings.
        </p>
      </div>

      {user.verifiedStudent ? (
        <p role="status" className="rounded-xl border bg-muted px-4 py-3 text-sm">
          ✓ You are a verified student of {user.verifiedStudent.universityName}.
        </p>
      ) : (
        <form onSubmit={handleSubmit} noValidate className="grid gap-4">
          {/* Metin, sunucunun geçerli saydığı (en son) linkin adresini gösterir. */}
          {pending && (
            <p role="status" className="rounded-xl border bg-muted px-4 py-3 text-sm">
              {justSent
                ? `We sent a link to ${pending.email}. It is valid for 24 hours. Open it to finish verifying.`
                : `A link was sent to ${pending.email}. It is valid until ${formatDateTime(pending.expiresAt)}. You can request a new one below; the older link will stop working.`}
            </p>
          )}
          {formError && <Alert>{formError}</Alert>}
          <TextField
            label="University email"
            type="email"
            autoComplete="email"
            placeholder="name@itu.edu.tr"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            error={error}
          />
          <Button type="submit" size="lg" disabled={submitting}>
            {submitting ? 'Sending…' : pending ? 'Send a new link' : 'Send verification link'}
          </Button>
        </form>
      )}

      <p className="text-sm text-muted-foreground">
        <Link to="/profile" className="font-medium text-foreground underline underline-offset-4">
          Back to profile
        </Link>
      </p>
    </section>
  )
}
