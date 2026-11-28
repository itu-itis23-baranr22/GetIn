import { Link } from 'react-router'
import { Button } from '@/components/ui/button'

export default function NotFoundPage() {
  return (
    <section className="grid justify-items-start gap-4 py-24">
      <p className="text-xs font-bold uppercase tracking-[0.16em] text-primary">404</p>
      <h1 className="font-display text-4xl font-bold tracking-tight">Page not found</h1>
      <p className="text-muted-foreground">The page you are looking for may have been moved or may never have existed.</p>
      <Button asChild>
        <Link to="/">Back to home</Link>
      </Button>
    </section>
  )
}
