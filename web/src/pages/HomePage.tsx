import { Link } from 'react-router'
import { Button } from '@/components/ui/button'
import { useApiHealth, type ApiHealthState } from '@/hooks/useApiHealth'

const STATUS_TEXT: Record<ApiHealthState, string> = {
  loading: 'Checking backend…',
  ok: 'Backend connection successful',
  error: 'Could not reach the backend',
}

const STATUS_COLOR: Record<ApiHealthState, string> = {
  loading: 'text-muted-foreground',
  ok: 'text-secondary',
  error: 'text-primary',
}

export default function HomePage() {
  const health = useApiHealth()

  return (
    <section className="grid gap-6 py-16 md:py-24">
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
        <Button asChild size="lg">
          <Link to="/register">Join GetIn</Link>
        </Button>
        <Button asChild variant="outline" size="lg">
          <Link to="/login">I already have an account</Link>
        </Button>
      </div>
      <p role="status" data-state={health} className={`text-sm ${STATUS_COLOR[health]}`}>
        {STATUS_TEXT[health]}
      </p>
    </section>
  )
}
