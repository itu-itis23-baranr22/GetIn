import { useState, type FormEvent } from 'react'
import { Link, useLocation } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import PasswordField from '@/components/PasswordField'
import TextField from '@/components/TextField'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'
import { validateLogin, type FormErrors, type LoginValues } from '@/lib/validation'

export default function LoginPage() {
  const { signIn } = useAuth()
  const notice = (useLocation().state as { notice?: string } | null)?.notice
  const [values, setValues] = useState<LoginValues>({ email: '', password: '' })
  const [errors, setErrors] = useState<FormErrors<LoginValues>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const found = validateLogin(values)
    setErrors(found)
    setFormError(null)
    if (Object.keys(found).length > 0) return

    setSubmitting(true)
    try {
      // Başarılı girişte GuestRoute kullanıcıyı geldiği adrese (ya da profile) yönlendirir.
      await signIn({ email: values.email.trim(), password: values.password })
    } catch (error) {
      setSubmitting(false)
      const fromServer = fieldErrorMap(toProblem(error))
      if (Object.keys(fromServer).length > 0) setErrors(fromServer as FormErrors<LoginValues>)
      else setFormError(errorMessage(error))
    }
  }

  return (
    <section className="mx-auto grid w-full max-w-md gap-6 py-12 md:py-20">
      <div className="grid gap-2">
        <h1 className="font-display text-4xl font-bold tracking-tight">Welcome back</h1>
        <p className="text-muted-foreground">Sign in to your GetIn account.</p>
      </div>

      <form onSubmit={handleSubmit} noValidate className="grid gap-4">
        {notice && (
          <p role="status" className="rounded-xl border bg-muted px-4 py-3 text-sm">
            {notice}
          </p>
        )}
        {formError && <Alert>{formError}</Alert>}
        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          value={values.email}
          onChange={(event) => setValues({ ...values, email: event.target.value })}
          error={errors.email}
        />
        <PasswordField
          label="Password"
          autoComplete="current-password"
          value={values.password}
          onChange={(event) => setValues({ ...values, password: event.target.value })}
          error={errors.password}
        />
        <Link
          to="/forgot-password"
          className="justify-self-start text-sm text-muted-foreground underline underline-offset-4 hover:text-foreground"
        >
          Forgot password?
        </Link>
        <Button type="submit" size="lg" disabled={submitting}>
          {submitting ? 'Signing in…' : 'Sign in'}
        </Button>
      </form>

      <p className="text-sm text-muted-foreground">
        New to GetIn?{' '}
        <Link to="/register" className="font-medium text-foreground underline underline-offset-4">
          Create an account
        </Link>
      </p>
    </section>
  )
}
