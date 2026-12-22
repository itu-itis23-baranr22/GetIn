import { useEffect, useId, useState } from 'react'
import { Link } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import ListingCard from '@/components/discover/ListingCard'
import { Button } from '@/components/ui/button'
import type { CurrentUser } from '@/lib/auth-api'
import { getRecommendations, type Recommendations } from '@/lib/discover'

type Load =
  | { key: string; kind: 'ok'; data: Recommendations }
  | { key: string; kind: 'error' }

const BASIS_LABEL = {
  interests: 'Based on your interests',
  interests_and_history: 'Based on your interests and past activities',
} as const

function interestsKey(user: CurrentUser): string {
  return `${user.id}|${user.interests.map((item) => `${item.categoryId}:${item.experienceLevel}`).join(',')}`
}

function RecommendationsList({ user }: { user: CurrentUser }) {
  const headingId = useId()
  const key = interestsKey(user)
  const [load, setLoad] = useState<Load | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    getRecommendations(controller.signal)
      .then((data): Load => ({ key, kind: 'ok', data }))
      .catch((): Load | null => (controller.signal.aborted ? null : { key, kind: 'error' }))
      .then((next) => next && !controller.signal.aborted && setLoad(next))
    return () => controller.abort()
  }, [key])

  const current = load?.key === key ? load : null

  return (
    <section
      aria-labelledby={headingId}
      className="grid gap-3 rounded-card border bg-muted/30 p-5"
    >
      <div className="grid gap-0.5">
        <h2 id={headingId} className="font-display text-xl font-bold">
          Recommended for you
        </h2>
        {current?.kind === 'ok' && current.data.items.length > 0 && (
          <p className="text-sm text-muted-foreground">{BASIS_LABEL[current.data.basis]}</p>
        )}
      </div>

      {!current && <p className="text-sm text-muted-foreground">Loading recommendations…</p>}

      {current?.kind === 'error' && (
        <p role="status" className="text-sm text-muted-foreground">
          Recommendations could not be loaded right now.
        </p>
      )}

      {current?.kind === 'ok' && current.data.items.length === 0 && user.interests.length === 0 && (
        <div className="grid justify-items-start gap-2">
          <p className="text-sm text-muted-foreground">
            Add interests to your profile to get personalised recommendations.
          </p>
          <Button asChild variant="outline" size="sm">
            <Link to="/profile/edit">Add interests</Link>
          </Button>
        </div>
      )}

      {current?.kind === 'ok' && current.data.items.length === 0 && user.interests.length > 0 && (
        <p className="text-sm text-muted-foreground">
          No recommended activities right now. Browse upcoming activities below.
        </p>
      )}

      {current?.kind === 'ok' && current.data.items.length > 0 && (
        <ul aria-label="Recommended activities" className="grid gap-3 md:grid-cols-2">
          {current.data.items.map((listing) => (
            <li key={listing.id}>
              <ListingCard listing={listing} />
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

/**
 * Kişiselleştirilmiş öneriler (US-26; FR-39, FR-40, UC-16). Yalnızca oturum açmış kullanıcılara
 * gösterilir; servis hatasında keşif listesini engellemez (NFR-11).
 */
export default function RecommendationsSection() {
  const { status, user } = useAuth()
  if (status !== 'authenticated' || !user) return null
  return <RecommendationsList user={user} />
}
