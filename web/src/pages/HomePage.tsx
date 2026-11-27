import { useApiHealth, type ApiHealthState } from '@/hooks/useApiHealth'

const STATUS_TEXT: Record<ApiHealthState, string> = {
  loading: 'Backend kontrol ediliyor…',
  ok: 'Backend bağlantısı başarılı',
  error: 'Backend’e ulaşılamadı',
}

export default function HomePage() {
  const health = useApiHealth()

  return (
    <main className="home">
      <h1>GetIn</h1>
      <p>Find people. Share experiences. Get involved.</p>
      <p role="status" data-state={health}>
        {STATUS_TEXT[health]}
      </p>
    </main>
  )
}
