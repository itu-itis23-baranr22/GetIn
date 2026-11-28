import { Link } from 'react-router'
import { Button } from '@/components/ui/button'
import { useApiHealth, type ApiHealthState } from '@/hooks/useApiHealth'

const STATUS_TEXT: Record<ApiHealthState, string> = {
  loading: 'Backend kontrol ediliyor…',
  ok: 'Backend bağlantısı başarılı',
  error: 'Backend’e ulaşılamadı',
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
        Kampüste bu hafta
      </p>
      <h1 className="max-w-[14ch] font-display text-5xl leading-[1.02] font-bold tracking-tight md:text-7xl">
        Yalnız yapma, <em className="text-primary">birlikte</em> yap.
      </h1>
      <p className="max-w-xl text-lg text-muted-foreground">
        Üniversite öğrencileriyle ortak ilgi alanlarında buluş, ilan aç, etkinliklere katıl.
      </p>
      <div className="flex flex-wrap gap-3">
        <Button asChild size="lg">
          <Link to="/kayit">Hemen katıl</Link>
        </Button>
        <Button asChild variant="outline" size="lg">
          <Link to="/giris">Giriş yap</Link>
        </Button>
      </div>
      <p role="status" data-state={health} className={`text-sm ${STATUS_COLOR[health]}`}>
        {STATUS_TEXT[health]}
      </p>
    </section>
  )
}
