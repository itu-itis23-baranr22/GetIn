import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import TextField from '@/components/TextField'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { requestPasswordReset } from '@/lib/auth-api'
import { errorMessage } from '@/lib/problem'
import { validateForgotPassword } from '@/lib/validation'

/** Adres kayıtlı olsun olmasın aynı mesaj gösterilir (FR-02.4, US-32-S3). */
export const RESET_REQUESTED_MESSAGE =
  'If an account exists for this address, we sent a link. It is valid for 1 hour.'

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [error, setError] = useState<string | undefined>()
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [sent, setSent] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const found = validateForgotPassword(email)
    setError(found.email)
    setFormError(null)
    if (found.email) return

    setSubmitting(true)
    try {
      await requestPasswordReset(email.trim())
      setSent(true)
    } catch (caught) {
      // Ağ ve sunucu hatasında genel mesaj; adres hakkında bir şey söylenmez.
      setFormError(errorMessage(caught))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="mx-auto grid w-full max-w-md gap-6 py-12 md:py-20">
      <div className="grid gap-2">
        <h1 className="font-display text-4xl font-bold tracking-tight">Reset your password</h1>
        <p className="text-muted-foreground">
          Enter the email address of your account and we will send you a link to set a new password.
        </p>
      </div>

      {sent ? (
        <p role="status" className="rounded-xl border bg-muted px-4 py-3 text-sm">
          {RESET_REQUESTED_MESSAGE}
        </p>
      ) : (
        <form onSubmit={handleSubmit} noValidate className="grid gap-4">
          {formError && <Alert>{formError}</Alert>}
          <TextField
            label="Email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            error={error}
          />
          <Button type="submit" size="lg" disabled={submitting}>
            {submitting ? 'Sending…' : 'Send reset link'}
          </Button>
        </form>
      )}

      <p className="text-sm text-muted-foreground">
        <Link to="/login" className="font-medium text-foreground underline underline-offset-4">
          Back to sign in
        </Link>
      </p>
    </section>
  )
}
