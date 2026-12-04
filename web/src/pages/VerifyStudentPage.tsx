import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import PageLoader from '@/components/PageLoader'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  confirmStudentVerification,
  getMe,
  type StudentVerificationResult,
} from '@/lib/auth-api'
import { loadSession } from '@/lib/auth-storage'
import { errorMessage, toProblem } from '@/lib/problem'

type Result =
  | { token: string; kind: 'ok'; university: string }
  | { token: string; kind: 'invalid' }
  | { token: string; kind: 'error'; message: string }

/** E-postadaki `/verify-student?token=…` bağlantısının açtığı sayfa (US-07-S1, S3, S5). Giriş gerektirmez. */
export default function VerifyStudentPage() {
  const token = useSearchParams()[0].get('token')
  const { status, updateUser } = useAuth()
  const [result, setResult] = useState<Result | null>(null)
  // Token tek kullanımlıktır: geliştirmede (StrictMode) efekt iki kez çalışsa da istek bir kez atılır.
  const started = useRef<{ token: string; promise: Promise<Result> } | null>(null)

  useEffect(() => {
    if (!token) return
    if (started.current?.token !== token) {
      const promise = confirmStudentVerification(token)
        .then(async (done: StudentVerificationResult): Promise<Result> => {
          // Giriş yapılmışsa profildeki rozet hemen güncel görünsün.
          if (loadSession()) {
            try {
              updateUser(await getMe())
            } catch {
              // Rozet bir sonraki açılışta zaten gelir.
            }
          }
          return { token, kind: 'ok', university: done.verifiedStudent.universityName }
        })
        .catch((error: unknown): Result =>
          toProblem(error)?.code === 'VERIFICATION_TOKEN_INVALID'
            ? { token, kind: 'invalid' }
            : { token, kind: 'error', message: errorMessage(error) },
        )
      started.current = { token, promise }
    }
    let active = true
    started.current.promise.then((next) => active && setResult(next))
    return () => {
      active = false
    }
  }, [token, updateUser])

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
      <section className="mx-auto grid w-full max-w-md gap-4 py-12">
        <Alert>{result.message}</Alert>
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
