import { Link } from 'react-router'
import { Button } from '@/components/ui/button'

export default function ForbiddenPage() {
  return (
    <section className="grid justify-items-start gap-4 py-24">
      <p className="text-xs font-bold uppercase tracking-[0.16em] text-primary">403</p>
      <h1 className="font-display text-4xl font-bold tracking-tight">Access denied</h1>
      <p className="text-muted-foreground">Only moderators can open this page.</p>
      <Button asChild>
        <Link to="/">Back to home</Link>
      </Button>
    </section>
  )
}
