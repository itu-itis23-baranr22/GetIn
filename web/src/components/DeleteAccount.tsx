import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import PasswordField from '@/components/PasswordField'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { deleteMe } from '@/lib/auth-api'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'

const CONSEQUENCES = [
  'Your name, email address, photo, bio, interests and student verification are removed.',
  'Your upcoming listings are cancelled and the participants are notified.',
  'You leave the activities you joined, without a penalty. Your places go to the waitlist.',
  'Your messages stay on the boards, shown as written by “Deleted user”.',
  'The ratings you received are deleted. The ratings you gave still count, without your name.',
  'If you are the only administrator of a club, its longest-standing member takes over. A club without other members is closed.',
]

/** Kendi profilimde hesabı silme (US-06; FR-06.1). Sonuçları gösterir ve şifreyle onay ister (NFR-09.2). */
export default function DeleteAccount() {
  const { discardSession } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [password, setPassword] = useState('')
  const [passwordError, setPasswordError] = useState<string>()
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const deletedRef = useRef(false)
  const mountedRef = useRef(false)

  // Hesap silinince oturum, ana sayfaya geçilip bu bileşen kalkınca kapatılır: daha erken kapansa
  // ProtectedRoute kullanıcıyı ana sayfa yerine girişe yönlendirirdi. Token sunucuda zaten geçersizdir.
  useEffect(() => {
    mountedRef.current = true
    return () => {
      mountedRef.current = false
      if (deletedRef.current) discardSession()
    }
  }, [discardSession])

  function close() {
    setOpen(false)
    setPassword('')
    setPasswordError(undefined)
    setFormError(null)
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (submitting) return
    setFormError(null)
    setPasswordError(password ? undefined : 'Enter your password.')
    if (!password) return

    setSubmitting(true)
    try {
      await deleteMe(password)
    } catch (error) {
      setSubmitting(false)
      const fromServer = fieldErrorMap(toProblem(error))
      if (fromServer.password) setPasswordError(fromServer.password)
      else setFormError(errorMessage(error))
      return
    }
    if (!mountedRef.current) {
      discardSession() // Silme sürerken başka sayfaya geçildi.
      return
    }
    deletedRef.current = true
    navigate('/', { replace: true, state: { notice: 'Your account has been deleted.' } })
  }

  if (!open) {
    return (
      <Button variant="ghost" size="sm" className="justify-self-start" onClick={() => setOpen(true)}>
        Delete account
      </Button>
    )
  }

  return (
    <section
      aria-label="Delete account"
      className="grid gap-4 rounded-card border border-primary/50 bg-card p-5 text-card-foreground"
    >
      <h2 className="text-xs font-bold tracking-[0.12em] text-muted-foreground uppercase">
        Delete account
      </h2>
      <p className="text-sm font-semibold">This is permanent and cannot be undone.</p>
      <ul className="grid list-disc gap-1 pl-5 text-sm">
        {CONSEQUENCES.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
      <form onSubmit={handleSubmit} noValidate className="grid gap-4">
        {formError && <Alert>{formError}</Alert>}
        <PasswordField
          label="Enter your password to confirm"
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          error={passwordError}
        />
        <div className="flex flex-wrap gap-3">
          <Button type="submit" disabled={submitting}>
            {submitting ? 'Deleting…' : 'Delete my account'}
          </Button>
          <Button type="button" variant="ghost" onClick={close} disabled={submitting}>
            Keep my account
          </Button>
        </div>
      </form>
    </section>
  )
}
