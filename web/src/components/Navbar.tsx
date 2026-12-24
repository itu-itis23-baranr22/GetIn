import { Link, useNavigate } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import ThemeToggle from '@/components/ThemeToggle'
import { Button } from '@/components/ui/button'
import { useUnreadCount } from '@/hooks/useUnreadCount'

export default function Navbar() {
  const { status, user, signOut } = useAuth()
  const navigate = useNavigate()
  const unread = useUnreadCount()

  async function handleSignOut() {
    await signOut()
    navigate('/', { replace: true })
  }

  // Dar ekranda bağlantılar birkaç satıra yayılır: yapışık kalırsa ekranın büyük kısmını kaplar.
  return (
    <header className="top-0 z-10 border-b bg-background/85 backdrop-blur md:sticky">
      <nav
        aria-label="Main navigation"
        className="mx-auto flex max-w-6xl flex-wrap items-center gap-2 px-6 py-3"
      >
        <Link to="/" className="font-display text-2xl font-bold tracking-tight">
          Get<span className="text-primary">In</span>
        </Link>
        {/* Dar ekranda (flex-wrap) düğmeler taşmak yerine alt satıra geçer. */}
        <span className="flex-1" />
        <Button asChild variant="ghost" size="sm">
          <Link to="/discover">Discover</Link>
        </Button>
        <Button asChild variant="ghost" size="sm">
          <Link to="/clubs">Clubs</Link>
        </Button>
        <ThemeToggle />
        {/* Oturum doğrulanırken (loading) yanlış düğmeler görünmesin diye hiçbiri gösterilmez. */}
        {status === 'anonymous' && (
          <>
            <Button asChild variant="outline" size="sm">
              <Link to="/login">Sign in</Link>
            </Button>
            <Button asChild size="sm">
              <Link to="/register">Sign up</Link>
            </Button>
          </>
        )}
        {status === 'authenticated' && (
          <>
            {user?.isModerator && (
              <Button asChild variant="ghost" size="sm">
                <Link to="/moderation">Moderation</Link>
              </Button>
            )}
            <Button asChild size="sm">
              <Link to="/listings/new">Create listing</Link>
            </Button>
            {/* PO kararı (#166): "My listings" ve "My requests" menüden kalktı; sayfalar duruyor ve
                "My activities" sayfasından bağlanıyor. */}
            <Button asChild variant="ghost" size="sm">
              <Link to="/my-activities">My activities</Link>
            </Button>
            <Button asChild variant="ghost" size="sm">
              {/* WCAG 2.5.3 (#54): erişilebilir ad görünen metinle başlar ("Notifications 3 unread"). */}
              <Link to="/notifications">
                Notifications
                {unread !== null && unread > 0 && (
                  <>
                    {' '}
                    <span className="rounded-full bg-primary px-1.5 text-xs text-primary-foreground">
                      {unread}
                    </span>
                    {' '}
                    <span className="sr-only">unread</span>
                  </>
                )}
              </Link>
            </Button>
            <Button asChild variant="outline" size="sm">
              <Link to="/profile">Profile</Link>
            </Button>
            <Button variant="ghost" size="sm" onClick={handleSignOut}>
              Sign out
            </Button>
          </>
        )}
      </nav>
    </header>
  )
}
