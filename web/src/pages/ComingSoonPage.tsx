import { Link } from 'react-router'
import { Button } from '@/components/ui/button'

/** Henüz geliştirilmemiş sayfalar için geçici yer tutucu (giriş, kayıt…). */
export default function ComingSoonPage({ title }: { title: string }) {
  return (
    <section className="grid justify-items-start gap-4 py-24">
      <h1 className="font-display text-4xl font-bold tracking-tight">{title}</h1>
      <p className="text-muted-foreground">Bu sayfa yakında burada olacak.</p>
      <Button asChild variant="outline">
        <Link to="/">Ana sayfaya dön</Link>
      </Button>
    </section>
  )
}
