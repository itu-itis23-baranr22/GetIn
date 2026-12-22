import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import ClubEvents from '@/components/clubs/ClubEvents'
import MembersSection from '@/components/clubs/MembersSection'
import MembershipPanel from '@/components/clubs/MembershipPanel'
import PendingRequests from '@/components/clubs/PendingRequests'
import PageLoader from '@/components/PageLoader'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { getClub, type Club } from '@/lib/club-api'
import { errorMessage, toProblem } from '@/lib/problem'

type Result =
  | { clubId: string; kind: 'ok'; club: Club }
  | { clubId: string; kind: 'not-found' }
  | { clubId: string; kind: 'error'; message: string }

function ClubNotFound() {
  return (
    <section className="grid justify-items-start gap-4 py-24">
      <p className="text-xs font-bold uppercase tracking-[0.16em] text-primary">404</p>
      <h1 className="font-display text-4xl font-bold tracking-tight">Club not found</h1>
      <p className="text-muted-foreground">This club does not exist or is not visible yet.</p>
      <Button asChild>
        <Link to="/clubs">All clubs</Link>
      </Button>
    </section>
  )
}

/**
 * Kulüp sayfası (US-34-S1, FR-17): açıklama, üye sayısı, yaklaşan resmi etkinlikler, üyelik.
 * Yöneticiye bekleyen istekler ve üye yönetimi (US-14). Bekleyen kulüp yalnızca başvurana görünür.
 */
export default function ClubPage() {
  const { clubId = '' } = useParams()
  const { status } = useAuth()
  const [version, setVersion] = useState(0)
  const [result, setResult] = useState<Result | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    getClub(clubId)
      .then((club): Result => ({ clubId, kind: 'ok', club }))
      .catch((error: unknown): Result => {
        const code = toProblem(error)?.status
        // Geçersiz biçimli kimlik (422) de "yok" sayılır.
        if (code === 404 || code === 422) return { clubId, kind: 'not-found' }
        return { clubId, kind: 'error', message: errorMessage(error) }
      })
      .then((next) => active && setResult(next))
    return () => {
      active = false
    }
  }, [clubId, version, status])

  // Başka kulüpten gelen eski sonuç gösterilmez; aynı kulübün yenilenmesi ekranı silmez.
  if (!result || result.clubId !== clubId) return <PageLoader />
  if (result.kind === 'not-found') return <ClubNotFound />
  if (result.kind === 'error') {
    return (
      <section className="mx-auto grid w-full max-w-2xl gap-4 py-12">
        <Alert>{result.message}</Alert>
      </section>
    )
  }

  const { club } = result
  const isAdmin = club.viewer.role === 'admin'
  const active = club.status === 'active'

  function changed(message: string) {
    setNotice(message)
    setVersion((current) => current + 1)
  }

  return (
    <section className="grid gap-8 py-10 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
      <div className="grid content-start gap-6">
        <div className="grid gap-2">
          <p className="text-sm font-semibold text-secondary">{club.university.name}</p>
          <h1 className="font-display text-4xl font-bold tracking-tight">{club.name}</h1>
          <p className="text-sm text-muted-foreground">
            {club.memberCount} {club.memberCount === 1 ? 'member' : 'members'}
          </p>
        </div>
        {club.status === 'pending' && (
          <p role="note" className="rounded-xl border border-primary/50 bg-primary/10 px-4 py-3 text-sm">
            Awaiting moderator approval. The club is not visible to others until it is approved; you
            become its first administrator then.
          </p>
        )}
        {club.status === 'rejected' && (
          <p role="note" className="rounded-xl border border-primary/50 bg-primary/10 px-4 py-3 text-sm">
            This club request was rejected by a moderator.
          </p>
        )}
        <p className="whitespace-pre-wrap">{club.description}</p>
        {notice && (
          <p role="status" className="rounded-xl bg-muted px-4 py-3 text-sm font-semibold">
            {notice}
          </p>
        )}
        {active && <ClubEvents clubId={club.id} />}
      </div>

      {active && (
        <div className="grid content-start gap-6">
          <MembershipPanel club={club} onChanged={changed} />
          {isAdmin && (
            <section
              aria-labelledby="manage-club"
              className="grid gap-5 rounded-card border bg-card p-5 text-card-foreground"
            >
              <h2 id="manage-club" className="font-display text-2xl font-bold">
                Manage club
              </h2>
              {/* FR-16: resmi etkinlik yalnızca aktif kulübün yöneticisi tarafından açılır. */}
              <Button asChild className="justify-self-start">
                <Link to={`/listings/new?clubId=${encodeURIComponent(club.id)}`}>
                  Create official event
                </Link>
              </Button>
              <PendingRequests clubId={club.id} version={version} onChanged={changed} />
            </section>
          )}
          {/* Üye listesi oturum ister; ziyaretçiye gösterilmez. */}
          {status === 'authenticated' && (
            <div className="rounded-card border bg-card p-5 text-card-foreground">
              <MembersSection clubId={club.id} canManage={isAdmin} version={version} onChanged={changed} />
            </div>
          )}
        </div>
      )}
    </section>
  )
}
