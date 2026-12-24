import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useLocation } from 'react-router'
import { Check, Compass, Crown, MapPin, Mountain, Star, Target, Users, type LucideIcon } from 'lucide-react'
import { useAuth } from '@/auth/useAuth'
import PasswordField from '@/components/PasswordField'
import TextField from '@/components/TextField'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'
import { cn } from '@/lib/utils'
import { validateLogin, type FormErrors, type LoginValues } from '@/lib/validation'

function Wordmark({ className }: { className?: string }) {
  return (
    <Link to="/" aria-label="GetIn home" className={cn('font-display font-bold tracking-tight', className)}>
      Get<span className="text-primary">In</span>
    </Link>
  )
}

interface ShowcaseCardProps {
  icon: LucideIcon
  title: string
  meta: string
  cover: string
  /** Simgenin kapaktaki yeri: yan kartlarda ortadaki kartın arkasında kalmasın. */
  iconSide?: 'start' | 'center' | 'end'
  className?: string
  children?: ReactNode
}

/** Süs amaçlı örnek etkinlik kartı (gerçek ilan değildir). */
function ShowcaseCard({ icon: Icon, title, meta, cover, iconSide = 'center', className, children }: ShowcaseCardProps) {
  return (
    <div className={cn('absolute overflow-hidden rounded-3xl border bg-card shadow-2xl shadow-black/40', className)}>
      <div
        className={cn(
          'grid h-3/5 items-center',
          { start: 'justify-items-start pl-7', center: 'justify-items-center', end: 'justify-items-end pr-7' }[iconSide],
          cover,
        )}
      >
        <Icon className="size-14 text-white/90" strokeWidth={1.5} />
      </div>
      <div className="grid gap-1.5 p-4">
        <p className="font-display text-base leading-tight font-semibold text-card-foreground">{title}</p>
        <p className="flex items-center gap-1 text-xs text-muted-foreground">
          <MapPin className="size-3" />
          {meta}
        </p>
        {children}
      </div>
    </div>
  )
}

/** Sol paneldeki görsel: üst üste duran örnek etkinlik kartları ve küçük rozetler. */
function Showcase() {
  return (
    <div aria-hidden className="relative h-[24rem] w-[26rem] select-none">
      <ShowcaseCard
        icon={Mountain}
        title="Belgrad Forest walk"
        meta="Sat 10:00 · Sarıyer"
        cover="bg-linear-to-br from-emerald-400 to-teal-700"
        iconSide="start"
        className="top-12 left-0 h-72 w-48 -rotate-8"
      />
      <ShowcaseCard
        icon={Crown}
        title="Chess café meetup"
        meta="Sun 15:00 · Beşiktaş"
        cover="bg-linear-to-br from-sky-400 to-indigo-700"
        iconSide="end"
        className="top-14 right-0 h-72 w-48 rotate-7"
      />
      <ShowcaseCard
        icon={Target}
        title="Laser tag night"
        meta="Fri 19:00 · Kadıköy"
        cover="bg-linear-to-br from-orange-400 via-primary to-pink-600"
        className="top-0 left-1/2 z-10 h-80 w-56 -translate-x-1/2"
      >
        <span className="mt-1 justify-self-start rounded-full bg-primary/15 px-2.5 py-0.5 text-xs font-semibold text-primary">
          3 places left
        </span>
      </ShowcaseCard>

      <span className="absolute top-2 left-10 z-20 flex items-center gap-1.5 rounded-full bg-card px-3 py-1.5 text-sm font-semibold text-card-foreground shadow-lg">
        <Users className="size-4 text-primary" />
        12 going
      </span>
      <span className="absolute top-48 right-2 z-20 flex items-center gap-1 rounded-full bg-secondary px-3 py-1.5 text-sm font-semibold text-secondary-foreground shadow-lg">
        <Check className="size-4" />
        Joined
      </span>
      <span className="absolute bottom-10 left-4 z-20 flex items-center gap-1 rounded-full bg-card px-3 py-1.5 text-sm font-semibold text-card-foreground shadow-lg">
        <Star className="size-4 fill-amber-400 text-amber-400" />
        4.9 trust
      </span>
    </div>
  )
}

/**
 * Giriş sayfası: tam ekran, iki sütun. Solda tanıtım (dar ekranda gizlenir), sağda form.
 * Navbar'sız durduğu için ana sayfaya logo, keşfe "Browse activities" ile dönülür.
 */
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
    <div className="grid min-h-screen lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
      <section aria-label="About GetIn" className="hidden flex-col px-10 py-8 lg:flex">
        <Wordmark className="self-start text-4xl" />
        <div className="flex flex-1 flex-col items-center justify-center gap-14 py-10">
          <p className="text-center text-4xl leading-snug font-medium tracking-tight xl:text-5xl xl:leading-snug">
            Find people, share experiences
            <br />
            and{' '}
            <span className="bg-linear-to-r from-primary to-pink-500 bg-clip-text text-transparent light:to-pink-700">
              get involved
            </span>
            .
          </p>
          <Showcase />
        </div>
      </section>

      <main className="flex flex-col bg-card px-6 py-10 sm:px-12 lg:border-l">
        <Wordmark className="self-center text-4xl lg:hidden" />
        <div className="mx-auto flex w-full max-w-xl flex-1 flex-col justify-center gap-6 py-10">
          <h1 className="text-xl font-semibold">Welcome back</h1>

          <form onSubmit={handleSubmit} noValidate className="grid gap-3">
            {notice && (
              <p role="status" className="rounded-xl border bg-muted px-4 py-3 text-sm">
                {notice}
              </p>
            )}
            {formError && <Alert>{formError}</Alert>}
            <TextField
              floating
              label="Email"
              type="email"
              autoComplete="email"
              value={values.email}
              onChange={(event) => setValues({ ...values, email: event.target.value })}
              error={errors.email}
            />
            <PasswordField
              floating
              label="Password"
              autoComplete="current-password"
              value={values.password}
              onChange={(event) => setValues({ ...values, password: event.target.value })}
              error={errors.password}
            />
            <Button type="submit" size="lg" className="mt-3 w-full" disabled={submitting}>
              {submitting ? 'Signing in…' : 'Sign in'}
            </Button>
            <Link
              to="/forgot-password"
              className="mt-2 justify-self-center text-base font-semibold hover:underline hover:underline-offset-4"
            >
              Forgot password?
            </Link>
          </form>

          <div className="mt-10 grid gap-3">
            <Button asChild size="lg" variant="ghost" className="w-full bg-muted text-foreground hover:bg-muted/70">
              <Link to="/discover">
                <Compass aria-hidden />
                Browse activities
              </Link>
            </Button>
            <Button
              asChild
              size="lg"
              variant="outline"
              className="w-full border-primary text-primary hover:bg-primary/10"
            >
              <Link to="/register">Create new account</Link>
            </Button>
          </div>
        </div>
        <p className="text-center text-xs tracking-wide text-muted-foreground">
          © {new Date().getFullYear()} GetIn · Find people. Share experiences. Get involved.
        </p>
      </main>
    </div>
  )
}
