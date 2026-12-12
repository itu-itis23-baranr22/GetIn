import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import CheckboxField from '@/components/CheckboxField'
import PasswordField from '@/components/PasswordField'
import TextField from '@/components/TextField'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'
import { validateRegister, type FormErrors, type RegisterValues } from '@/lib/validation'

const EMPTY: RegisterValues = {
  name: '',
  email: '',
  password: '',
  isAdult: false,
  privacyNoticeAccepted: false,
}

export default function RegisterPage() {
  const { signUp } = useAuth()
  const [values, setValues] = useState<RegisterValues>(EMPTY)
  const [errors, setErrors] = useState<FormErrors<RegisterValues>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  function update<K extends keyof RegisterValues>(key: K, value: RegisterValues[K]) {
    setValues((current) => ({ ...current, [key]: value }))
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const found = validateRegister(values)
    setErrors(found)
    setFormError(null)
    if (Object.keys(found).length > 0) return

    setSubmitting(true)
    try {
      // Başarılı kayıt kullanıcıyı giriş yapmış sayar; GuestRoute profile yönlendirir.
      await signUp({ ...values, name: values.name.trim(), email: values.email.trim() })
    } catch (error) {
      setSubmitting(false)
      const problem = toProblem(error)
      const fromServer = fieldErrorMap(problem)
      if (problem?.code === 'EMAIL_ALREADY_REGISTERED') {
        setErrors({ email: problem.detail ?? 'This email address is already in use.' })
      } else if (Object.keys(fromServer).length > 0) {
        setErrors(fromServer as FormErrors<RegisterValues>)
      } else {
        setFormError(errorMessage(error))
      }
    }
  }

  return (
    <section className="mx-auto grid w-full max-w-md gap-6 py-12 md:py-20">
      <div className="grid gap-2">
        <h1 className="font-display text-4xl font-bold tracking-tight">Create your account</h1>
        <p className="text-muted-foreground">
          Join GetIn to find people, share experiences and get involved.
        </p>
      </div>

      <form onSubmit={handleSubmit} noValidate className="grid gap-4">
        {formError && <Alert>{formError}</Alert>}
        <TextField
          label="Name"
          autoComplete="name"
          value={values.name}
          onChange={(event) => update('name', event.target.value)}
          error={errors.name}
        />
        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          value={values.email}
          onChange={(event) => update('email', event.target.value)}
          error={errors.email}
        />
        <PasswordField
          label="Password"
          autoComplete="new-password"
          value={values.password}
          onChange={(event) => update('password', event.target.value)}
          hint="At least 8 characters."
          error={errors.password}
        />
        <CheckboxField
          checked={values.isAdult}
          onChange={(event) => update('isAdult', event.target.checked)}
          error={errors.isAdult}
        >
          I am at least 18 years old
        </CheckboxField>
        <CheckboxField
          checked={values.privacyNoticeAccepted}
          onChange={(event) => update('privacyNoticeAccepted', event.target.checked)}
          error={errors.privacyNoticeAccepted}
        >
          I have read and accept the{' '}
          <Link
            to="/privacy"
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium underline underline-offset-4"
          >
            privacy notice
          </Link>
        </CheckboxField>
        <Button type="submit" size="lg" disabled={submitting}>
          {submitting ? 'Creating account…' : 'Sign up'}
        </Button>
      </form>

      <p className="text-sm text-muted-foreground">
        Already have an account?{' '}
        <Link to="/login" className="font-medium text-foreground underline underline-offset-4">
          Sign in
        </Link>
      </p>
    </section>
  )
}
