import { useNavigate } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import { Button } from '@/components/ui/button'
import type { ExperienceLevel } from '@/lib/auth-api'

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]!.toUpperCase())
    .join('')
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
}

const LEVEL_LABEL: Record<ExperienceLevel, string> = {
  beginner: 'Beginner',
  intermediate: 'Intermediate',
  advanced: 'Advanced',
}

/** Puan henüz yoksa (null) ya da kullanıcı yeni üyeyse "New member"; aksi hâlde tek ondalıkla "4.8 / 5". */
function trustLabel(trust: { score: number | null; isNewMember: boolean }): string {
  if (trust.isNewMember || trust.score === null) return 'New member'
  return `${Math.round(trust.score * 10) / 10} / 5`
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-1 border-b py-4 last:border-b-0 sm:grid-cols-[10rem_1fr]">
      <dt className="text-xs font-bold tracking-[0.12em] text-muted-foreground uppercase">{label}</dt>
      <dd className="text-sm">{children}</dd>
    </div>
  )
}

/** Giriş yapmış kullanıcının kendi profili (görüntüleme). Düzenleme ayrı bir işte eklenecek. */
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
        <div
          aria-hidden
          className="grid size-20 shrink-0 place-items-center rounded-full bg-gradient-to-br from-primary to-secondary font-display text-2xl font-bold text-primary-foreground"
        >
          {initials(user.displayName)}
        </div>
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
        <Row label="Trust">{trustLabel(user.trust)}</Row>
        <Row label="About">{user.bio ?? <span className="text-muted-foreground">No bio yet.</span>}</Row>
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

      <div>
        <Button variant="outline" onClick={handleSignOut}>
          Sign out
        </Button>
      </div>
    </section>
  )
}
