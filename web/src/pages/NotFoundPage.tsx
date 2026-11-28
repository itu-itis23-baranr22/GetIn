import { Link } from 'react-router'
import { Button } from '@/components/ui/button'

export default function NotFoundPage() {
  return (
    <section className="grid justify-items-start gap-4 py-24">
      <p className="text-xs font-bold uppercase tracking-[0.16em] text-primary">404</p>
      <h1 className="font-display text-4xl font-bold tracking-tight">Sayfa bulunamadı</h1>
      <p className="text-muted-foreground">Aradığın sayfa taşınmış ya da hiç var olmamış olabilir.</p>
      <Button asChild>
        <Link to="/">Ana sayfaya dön</Link>
      </Button>
    </section>
  )
}
