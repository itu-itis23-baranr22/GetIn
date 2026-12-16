import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import PageLoader from '@/components/PageLoader'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { confirmStudentVerification, getMe } from '@/lib/auth-api'
import { loadSession } from '@/lib/auth-storage'
import { errorMessage, toProblem } from '@/lib/problem'
import { confirmOnce } from '@/lib/student-verification-cache'

type Outcome =
  | { kind: 'ok'; university: string }
  | { kind: 'invalid' }
  | { kind: 'error'; message: string }

type Result = Outcome & { token: string }

/** E-postadaki `/verify-student?token=…` bağlantısının açtığı sayfa (US-07-S1, S3, S5). Giriş gerektirmez. */
export default function VerifyStudentPage() {
  const token = useSearchParams()[0].get('token')
  const { status, updateUser } = useAuth()
  const [result, setResult] = useState<Result | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!token) return
    let active = true
    confirmOnce(token, async (): Promise<Outcome> => {
      try {
        const done = await confirmStudentVerification(token)
        // Giriş yapılmışsa profildeki rozet güncellensin; sonucu beklemeden gösteririz, yenileme takılsa da
        // onay mesajı görünür.
        if (loadSession()) {
          getMe()
            .then((fresh) => updateUser(fresh))
            .catch(() => undefined) // Rozet bir sonraki açılışta zaten gelir.
        }
        return { kind: 'ok', university: done.verifiedStudent.universityName }
      } catch (error) {
        return toProblem(error)?.code === 'VERIFICATION_TOKEN_INVALID'
          ? { kind: 'invalid' }
          : { kind: 'error', message: errorMessage(error) }
      }
    }).then((outcome) => active && setResult({ ...outcome, token }))
    return () => {
      active = false
    }
  }, [token, attempt, updateUser])

  if (!token || result?.kind === 'invalid') {
    return (
      <section className="mx-auto grid w-full max-w-md justify-items-start gap-4 py-12 md:py-20">
        <h1 className="font-display text-4xl font-bold tracking-tight">Link invalid</h1>
        <p className="text-muted-foreground">
          {token
            ? 'This link has expired, was already used, or a newer link was sent. Request a new one to verify your student status.'
            : 'This verification link is incomplete. Request a new one to verify your student status.'}
        </p>
        <Button asChild>
          <Link to="/profile/verify">Request a new link</Link>
        </Button>
      </section>
    )
  }
  if (!result || result.token !== token) return <PageLoader />

  if (result.kind === 'error') {
    return (
      <section className="mx-auto grid w-full max-w-md justify-items-start gap-4 py-12">
        <Alert className="w-full">{result.message}</Alert>
        <div className="flex flex-wrap gap-3">
          <Button
            onClick={() => {
              setResult(null)
              setAttempt((current) => current + 1)
            }}
          >
            Try again
          </Button>
          <Button asChild variant="outline">
            <Link to="/">Back to home</Link>
          </Button>
        </div>
      </section>
    )
  }

  return (
    <section className="mx-auto grid w-full max-w-md justify-items-start gap-4 py-12 md:py-20">
      <h1 className="font-display text-4xl font-bold tracking-tight">You are verified</h1>
      <p role="status" className="text-muted-foreground">
        ✓ You are now a verified student of {result.university}.
      </p>
      <Button asChild>
        <Link to={status === 'anonymous' ? '/login' : '/profile'}>
          {status === 'anonymous' ? 'Sign in' : 'Go to your profile'}
        </Link>
      </Button>
    </section>
  )
}
