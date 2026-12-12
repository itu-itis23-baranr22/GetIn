import { useEffect, useState } from 'react'
import { Link, Navigate, useParams } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import Avatar from '@/components/Avatar'
import BlockButton from '@/components/BlockButton'
import PageLoader from '@/components/PageLoader'
import ReportDialog from '@/components/ReportDialog'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { getPublicProfile, type PublicProfile } from '@/lib/auth-api'
import { errorMessage, toProblem } from '@/lib/problem'
import { formatDate, LEVEL_LABEL, trustLabel } from '@/lib/profile'

type Result =
  | { userId: string; kind: 'ok'; profile: PublicProfile }
  | { userId: string; kind: 'not-found' }
  | { userId: string; kind: 'error'; message: string }

function UserNotFound() {
  return (
    <section className="grid justify-items-start gap-4 py-24">
      <p className="text-xs font-bold uppercase tracking-[0.16em] text-primary">404</p>
      <h1 className="font-display text-4xl font-bold tracking-tight">User not found</h1>
      <p className="text-muted-foreground">This member does not exist or is no longer on GetIn.</p>
      <Button asChild>
        <Link to="/">Back to home</Link>
      </Button>
    </section>
  )
}

/**
 * Başka bir kullanıcının herkese açık profili (US-05). Backend e-posta ve konumu zaten
 * göndermez; bu sayfa da yalnızca PublicProfile alanlarını gösterir.
 */
export default function PublicProfilePage() {
  const { userId = '' } = useParams()
  const { user: me } = useAuth()
  const [result, setResult] = useState<Result | null>(null)
  const isMe = me?.id === userId

  useEffect(() => {
    if (isMe) return
    let active = true
    getPublicProfile(userId)
      .then((profile): Result => ({ userId, kind: 'ok', profile }))
      .catch((error: unknown): Result => {
        const status = toProblem(error)?.status
        // Geçersiz biçimli kimlik (422) de "yok" sayılır.
        if (status === 404 || status === 422) return { userId, kind: 'not-found' }
        return { userId, kind: 'error', message: errorMessage(error) }
      })
      .then((next) => active && setResult(next))
    return () => {
      active = false
    }
  }, [userId, isMe])

  if (isMe) return <Navigate to="/profile" replace />
  // Başka bir profilden gelen eski sonuç yeni adreste gösterilmesin.
  if (!result || result.userId !== userId) return <PageLoader />
  if (result.kind === 'not-found') return <UserNotFound />
  if (result.kind === 'error') {
    return (
      <section className="mx-auto grid w-full max-w-2xl gap-4 py-12">
        <Alert>{result.message}</Alert>
      </section>
    )
  }

  const { profile } = result
  return (
    <section className="mx-auto grid w-full max-w-2xl gap-8 py-12 md:py-20">
      <div className="flex items-center gap-5">
        <Avatar name={profile.displayName} photoUrl={profile.photoUrl} />
        <div className="grid flex-1 gap-1">
          <h1 className="font-display text-4xl font-bold tracking-tight">{profile.displayName}</h1>
          {profile.verifiedStudent && (
            <p className="text-sm font-semibold text-secondary">
              ✓ Verified student · {profile.verifiedStudent.universityName}
            </p>
          )}
        </div>
        <ReportDialog targetType="user" targetId={profile.id} />
      </div>

      <dl className="rounded-card border bg-card px-6 text-card-foreground">
        <div className="grid gap-1 border-b py-4 sm:grid-cols-[10rem_1fr]">
          <dt className="text-xs font-bold tracking-[0.12em] text-muted-foreground uppercase">
            Member since
          </dt>
          <dd className="text-sm">{formatDate(profile.memberSince)}</dd>
        </div>
        <div className="grid gap-1 border-b py-4 sm:grid-cols-[10rem_1fr]">
          <dt className="text-xs font-bold tracking-[0.12em] text-muted-foreground uppercase">Trust</dt>
          <dd className="flex flex-wrap items-center gap-2 text-sm">
            {trustLabel(profile.trust)}
            {profile.trust.oftenCancels && (
              <span className="rounded-full border border-primary/50 bg-primary/10 px-3 py-0.5 text-xs font-semibold">
                Often cancels
              </span>
            )}
          </dd>
        </div>
        {profile.bio && (
          <div className="grid gap-1 border-b py-4 sm:grid-cols-[10rem_1fr]">
            <dt className="text-xs font-bold tracking-[0.12em] text-muted-foreground uppercase">About</dt>
            <dd className="text-sm">{profile.bio}</dd>
          </div>
        )}
        <div className="grid gap-1 py-4 sm:grid-cols-[10rem_1fr]">
          <dt className="text-xs font-bold tracking-[0.12em] text-muted-foreground uppercase">
            Interests
          </dt>
          <dd className="text-sm">
            {profile.interests.length === 0 ? (
              <span className="text-muted-foreground">No interests added yet.</span>
            ) : (
              <ul className="flex flex-wrap gap-2">
                {profile.interests.map((interest) => (
                  <li
                    key={interest.categoryId}
                    className="rounded-full border px-3 py-1 text-xs font-medium"
                  >
                    {interest.categoryName} · {LEVEL_LABEL[interest.experienceLevel]}
                  </li>
                ))}
              </ul>
            )}
          </dd>
        </div>
      </dl>

      <BlockButton
        key={profile.id}
        userId={profile.id}
        displayName={profile.displayName}
        blocked={profile.isBlockedByMe}
        onChange={(blocked) =>
          setResult({ userId, kind: 'ok', profile: { ...profile, isBlockedByMe: blocked } })
        }
      />
    </section>
  )
}
