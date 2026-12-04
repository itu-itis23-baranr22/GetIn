import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import Avatar from '@/components/Avatar'
import TrustBadge from '@/components/TrustBadge'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import type { UserSummary } from '@/lib/listings-api'
import { errorMessage } from '@/lib/problem'
import { formatDate, LEVEL_LABEL } from '@/lib/profile'
import { getMyBlocks, unblockUser } from '@/lib/ratings-api'

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-1 border-b py-4 last:border-b-0 sm:grid-cols-[10rem_1fr]">
      <dt className="text-xs font-bold tracking-[0.12em] text-muted-foreground uppercase">{label}</dt>
      <dd className="text-sm">{children}</dd>
    </div>
  )
}

/** Giriş yapmış kullanıcının kendi profili. Düzenleme `/profile/edit` sayfasındadır. */
export default function ProfilePage() {
  const { user, signOut } = useAuth()
  const navigate = useNavigate()
  if (!user) return null

  async function handleSignOut() {
    await signOut()
    navigate('/', { replace: true })
  }

  return (
    <section className="mx-auto grid w-full max-w-2xl gap-8 py-12 md:py-20">
      <div className="flex items-center gap-5">
        <Avatar name={user.displayName} photoUrl={user.photoUrl} />
        <div className="grid gap-1">
          <h1 className="font-display text-4xl font-bold tracking-tight">{user.displayName}</h1>
          <p className="text-muted-foreground">{user.email}</p>
          {user.verifiedStudent && (
            <p className="text-sm font-semibold text-secondary">
              ✓ Verified student · {user.verifiedStudent.universityName}
            </p>
          )}
        </div>
      </div>

      <dl className="rounded-card border bg-card px-6 text-card-foreground">
        <Row label="Member since">{formatDate(user.memberSince)}</Row>
        <Row label="Student status">
          {user.verifiedStudent
            ? `Verified at ${user.verifiedStudent.universityName}`
            : user.pendingStudentVerification
              ? `Verification link sent to ${user.pendingStudentVerification.email}. Check your inbox.`
              : 'Not verified yet'}
        </Row>
        <Row label="Trust">
          <TrustBadge trust={user.trust} />
        </Row>
        <Row label="About">
          {user.bio ? (
            <>
              <p>{user.bio}</p>
              {user.bioStatus === 'under_review' && (
                <p className="mt-2 text-xs text-muted-foreground">
                  Your bio is under review and is not shown to other members for now.
                </p>
              )}
            </>
          ) : (
            <span className="text-muted-foreground">No bio yet.</span>
          )}
        </Row>
        <Row label="Interests">
          {user.interests.length === 0 ? (
            <span className="text-muted-foreground">No interests added yet.</span>
          ) : (
            <ul className="flex flex-wrap gap-2">
              {user.interests.map((interest) => (
                <li
                  key={interest.categoryId}
                  className="rounded-full border px-3 py-1 text-xs font-medium"
                >
                  {interest.categoryName} · {LEVEL_LABEL[interest.experienceLevel]}
                </li>
              ))}
            </ul>
          )}
        </Row>
      </dl>

      <BlockedPeople />

      <div className="flex flex-wrap gap-3">
        <Button asChild>
          <Link to="/profile/edit">Edit profile</Link>
        </Button>
        <Button variant="outline" onClick={handleSignOut}>
          Sign out
        </Button>
      </div>
    </section>
  )
}

/** Engellediğim kişiler (US-40; FR-38). Liste istenince yüklenir. */
function BlockedPeople() {
  const [people, setPeople] = useState<UserSummary[] | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function load() {
    setLoading(true)
    setError(null)
    try {
      setPeople((await getMyBlocks()).items)
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setLoading(false)
    }
  }

  async function unblock(person: UserSummary) {
    setError(null)
    try {
      await unblockUser(person.id)
      setPeople((current) => (current ?? []).filter((item) => item.id !== person.id))
    } catch (caught) {
      setError(errorMessage(caught))
    }
  }

  return (
    <section className="grid justify-items-start gap-3">
      <h2 className="font-display text-2xl font-bold tracking-tight">Blocked people</h2>
      {error && <Alert>{error}</Alert>}
      {people === null ? (
        <Button type="button" variant="outline" size="sm" onClick={load} disabled={loading}>
          {loading ? 'Loading…' : 'Show blocked people'}
        </Button>
      ) : people.length === 0 ? (
        <p className="text-sm text-muted-foreground">You have not blocked anyone.</p>
      ) : (
        <ul className="grid w-full gap-2">
          {people.map((person) => (
            <li
              key={person.id}
              className="flex items-center justify-between gap-3 rounded-xl border px-4 py-2 text-sm"
            >
              <Link
                to={`/users/${person.id}`}
                className="font-medium underline-offset-4 hover:underline"
              >
                {person.displayName}
              </Link>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => unblock(person)}
                aria-label={`Unblock ${person.displayName}`}
              >
                Unblock
              </Button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
