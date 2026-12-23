import { Link, useLocation } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import { Button } from '@/components/ui/button'

export default function HomePage() {
  const { status } = useAuth()
  const notice = (useLocation().state as { notice?: string } | null)?.notice

  return (
    <section className="grid gap-6 py-16 md:py-24">
      {notice && status === 'anonymous' && (
        <p role="status" className="rounded-xl border bg-muted px-4 py-3 text-sm">
          {notice}
        </p>
      )}
      <p className="text-xs font-bold uppercase tracking-[0.16em] text-secondary">
        On campus this week
      </p>
      <h1 className="max-w-[16ch] font-display text-5xl leading-[1.02] font-bold tracking-tight md:text-7xl">
        Don't do it alone, do it <em className="text-primary">together</em>.
      </h1>
      <p className="max-w-xl text-lg text-muted-foreground">
        Meet university students who share your interests, post listings and join activities.
      </p>
      <div className="flex flex-wrap gap-3">
        {status === 'anonymous' && (
          <>
            <Button asChild size="lg">
              <Link to="/register">Join GetIn</Link>
            </Button>
            <Button asChild variant="outline" size="lg">
              <Link to="/login">I already have an account</Link>
            </Button>
          </>
        )}
        {status === 'authenticated' && (
          <Button asChild size="lg">
            <Link to="/profile">View your profile</Link>
          </Button>
        )}
      </div>
    </section>
  )
}
