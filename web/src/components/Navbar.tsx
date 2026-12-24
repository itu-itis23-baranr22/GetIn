import type { ReactNode } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import ThemeToggle from '@/components/ThemeToggle'
import { Button } from '@/components/ui/button'
import { useUnreadCount } from '@/hooks/useUnreadCount'

/** `path`, `to` adresinin kendisi ya da alt sayfası mı (ör. /profile → /profile/edit). */
function isUnder(path: string, to: string) {
  return path === to || path.startsWith(`${to}/`)
}

/**
 * Menü düğmesi: bulunulan sayfanınki turuncu (dolu) görünür ve `aria-current="page"` alır,
 * diğerleri sade kalır. `also`, aynı menü öğesine sayılan başka sayfalardır.
 */
function NavItem({ to, also = [], children }: { to: string; also?: string[]; children: ReactNode }) {
  const { pathname } = useLocation()
  const active = [to, ...also].some((path) => isUnder(pathname, path))
  return (
    <Button asChild variant={active ? 'default' : 'ghost'} size="sm">
      <Link to={to} aria-current={active ? 'page' : undefined}>
        {children}
      </Link>
    </Button>
  )
}

export default function Navbar() {
  const { status, user, signOut } = useAuth()
  const navigate = useNavigate()
  const unread = useUnreadCount()
  const onNotifications = isUnder(useLocation().pathname, '/notifications')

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
        <NavItem to="/discover">Discover</NavItem>
        <NavItem to="/clubs">Clubs</NavItem>
        <ThemeToggle />
        {/* Oturum doğrulanırken (loading) yanlış düğmeler görünmesin diye hiçbiri gösterilmez. */}
        {status === 'anonymous' && (
          <>
            <NavItem to="/login">Sign in</NavItem>
            <NavItem to="/register">Sign up</NavItem>
          </>
        )}
        {status === 'authenticated' && (
          <>
            {user?.isModerator && (
              <NavItem to="/moderation">Moderation</NavItem>
            )}
            <NavItem to="/listings/new">Create listing</NavItem>
            {/* PO kararı (#166): "My listings" ve "My requests" menüden kalktı; sayfalar duruyor ve
                "My activities" sayfasından bağlanıyor. */}
            <NavItem to="/my-activities" also={['/my-listings', '/my-requests']}>
              My activities
            </NavItem>
            {/* WCAG 2.5.3 (#54): erişilebilir ad görünen metinle başlar ("Notifications 3 unread"). */}
            <NavItem to="/notifications">
              Notifications
              {unread !== null && unread > 0 && (
                <>
                  {' '}
                  {/* Düğme turuncuyken rozet ters renge döner, yoksa zeminde kaybolur. */}
                  <span
                    className={`rounded-full px-1.5 text-xs ${
                      onNotifications ? 'bg-primary-foreground text-primary' : 'bg-primary text-primary-foreground'
                    }`}
                  >
                    {unread}
                  </span>
                  {' '}
                  <span className="sr-only">unread</span>
                </>
              )}
            </NavItem>
            <NavItem to="/profile">Profile</NavItem>
            <Button variant="ghost" size="sm" onClick={handleSignOut}>
              Sign out
            </Button>
          </>
        )}
      </nav>
    </header>
  )
}
