import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import PasswordField from '@/components/PasswordField'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { confirmPasswordReset } from '@/lib/auth-api'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'
import {
  validateResetPassword,
  type FormErrors,
  type ResetPasswordValues,
} from '@/lib/validation'

export const PASSWORD_CHANGED_NOTICE = 'Password changed, sign in with your new password.'

function LinkProblem({ title, children }: { title: string; children: string }) {
  return (
    <section className="mx-auto grid w-full max-w-md justify-items-start gap-4 py-12 md:py-20">
      <h1 className="font-display text-4xl font-bold tracking-tight">{title}</h1>
      <p className="text-muted-foreground">{children}</p>
      <Button asChild>
        <Link to="/forgot-password">Request a new link</Link>
      </Button>
    </section>
  )
}

/** E-postadaki `/reset-password?token=…` bağlantısının açtığı sayfa (US-32). */
export default function ResetPasswordPage() {
  const token = useSearchParams()[0].get('token')
  const { discardSession } = useAuth()
  const navigate = useNavigate()
  const [values, setValues] = useState<ResetPasswordValues>({ newPassword: '', confirmPassword: '' })
  const [errors, setErrors] = useState<FormErrors<ResetPasswordValues>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [linkInvalid, setLinkInvalid] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  if (!token || linkInvalid) {
    return (
      <LinkProblem title="Link invalid">
        {linkInvalid
          ? 'This link has already been used or has expired. Request a new one to set a new password.'
          : 'This password reset link is incomplete. Request a new one to set a new password.'}
      </LinkProblem>
    )
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const found = validateResetPassword(values)
    setErrors(found)
    setFormError(null)
    if (Object.keys(found).length > 0) return

    setSubmitting(true)
    try {
      await confirmPasswordReset(token!, values.newPassword)
      // Sunucu tüm oturumları kapattı; bu cihazdaki (varsa) açık oturum da temizlenir.
      discardSession()
      navigate('/login', { replace: true, state: { notice: PASSWORD_CHANGED_NOTICE } })
    } catch (error) {
      setSubmitting(false)
      const problem = toProblem(error)
      const fromServer = fieldErrorMap(problem)
      if (problem?.code === 'RESET_TOKEN_INVALID') {
        setLinkInvalid(true)
      } else if (fromServer.newPassword) {
        setErrors({ newPassword: fromServer.newPassword })
      } else {
        setFormError(errorMessage(error))
      }
    }
  }

  return (
    <section className="mx-auto grid w-full max-w-md gap-6 py-12 md:py-20">
      <div className="grid gap-2">
        <h1 className="font-display text-4xl font-bold tracking-tight">Set a new password</h1>
        <p className="text-muted-foreground">Choose a password you have not used before.</p>
      </div>

      <form onSubmit={handleSubmit} noValidate className="grid gap-4">
        {formError && <Alert>{formError}</Alert>}
        <PasswordField
          label="New password"
          autoComplete="new-password"
          value={values.newPassword}
          onChange={(event) => setValues({ ...values, newPassword: event.target.value })}
          hint="At least 8 characters."
          error={errors.newPassword}
        />
        <PasswordField
          label="Repeat new password"
          autoComplete="new-password"
          value={values.confirmPassword}
          onChange={(event) => setValues({ ...values, confirmPassword: event.target.value })}
          error={errors.confirmPassword}
        />
        <Button type="submit" size="lg" disabled={submitting}>
          {submitting ? 'Saving…' : 'Change password'}
        </Button>
      </form>
    </section>
  )
}
