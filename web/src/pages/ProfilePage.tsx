import { Link, useNavigate } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import Avatar from '@/components/Avatar'
import BlockedUsers from '@/components/BlockedUsers'
import DeleteAccount from '@/components/DeleteAccount'
import { Button } from '@/components/ui/button'
import { StudentBadge } from '@/components/UserBadges'
import { formatDate, LEVEL_LABEL, trustLabel } from '@/lib/profile'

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
    // Önce ana sayfaya; yoksa ProtectedRoute'un /login yönlendirmesiyle yarışır (Navbar'daki gibi).
    await navigate('/', { replace: true })
    await signOut()
  }

  return (
    <section className="mx-auto grid w-full max-w-2xl gap-8 py-12 md:py-20">
      <div className="flex items-center gap-5">
        <Avatar name={user.displayName} photoUrl={user.photoUrl} />
        <div className="grid gap-1">
          <h1 className="font-display text-4xl font-bold tracking-tight">{user.displayName}</h1>
          <p className="text-muted-foreground">{user.email}</p>
          <StudentBadge student={user.verifiedStudent} />
        </div>
      </div>

      <dl className="rounded-card border bg-card px-6 text-card-foreground">
        <Row label="Member since">{formatDate(user.memberSince)}</Row>
        <Row label="Student status">
          {user.verifiedStudent ? (
            `Verified at ${user.verifiedStudent.universityName}`
          ) : (
            <span className="grid justify-items-start gap-1">
              {user.pendingStudentVerification
                ? `Verification link sent to ${user.pendingStudentVerification.email}. Check your inbox.`
                : 'Not verified yet'}
              <Link
                to="/profile/verify"
                className="font-medium underline underline-offset-4 hover:text-primary"
              >
                {user.pendingStudentVerification ? 'Send a new link' : 'Verify your student status'}
              </Link>
            </span>
          )}
        </Row>
        <Row label="Trust">{trustLabel(user.trust)}</Row>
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
          ) : user.bioStatus === 'removed' ? (
            <span className="text-muted-foreground">Your bio was removed by a moderator.</span>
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

      <BlockedUsers />

      <div className="flex flex-wrap gap-3">
        <Button asChild>
          <Link to="/profile/edit">Edit profile</Link>
        </Button>
        <Button variant="outline" onClick={handleSignOut}>
          Sign out
        </Button>
      </div>

      <DeleteAccount />
    </section>
  )
}
