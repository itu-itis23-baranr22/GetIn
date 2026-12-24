import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { Menu, X } from 'lucide-react'
import { Link, useLocation, useNavigate } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import ThemeToggle from '@/components/ThemeToggle'
import { Button } from '@/components/ui/button'
import { useUnreadCount } from '@/hooks/useUnreadCount'

/** `path`, `to` adresinin kendisi ya da alt sayfası mı (ör. /profile → /profile/edit). */
function isUnder(path: string, to: string) {
  return path === to || path.startsWith(`${to}/`)
}

/** Oturumsuz kimlik doğrulama ekranlarında Discover ve Clubs bağlantıları gösterilmez. */
const AUTH_PAGES = ['/login', '/register', '/forgot-password', '/reset-password']

/**
 * Menü düğmesi: bulunulan sayfanınki turuncu (dolu) görünür ve `aria-current="page"` alır,
 * diğerleri sade kalır. `also`, aynı menü öğesine sayılan başka sayfalardır.
 */
function NavItem({
  to,
  also = [],
  onSelect,
  children,
}: {
  to: string
  also?: string[]
  onSelect?: () => void
  children: ReactNode
}) {
  const { pathname } = useLocation()
  const active = [to, ...also].some((path) => isUnder(pathname, path))
  return (
    <Button
      asChild
      variant={active ? 'default' : 'ghost'}
      size="sm"
      className="justify-start lg:justify-center lg:px-3"
    >
      <Link to={to} aria-current={active ? 'page' : undefined} onClick={onSelect}>
        {children}
      </Link>
    </Button>
  )
}

export default function Navbar() {
  const { status, user, signOut } = useAuth()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const unread = useUnreadCount()
  const onNotifications = isUnder(pathname, '/notifications')
  const hideBrowseLinks =
    status !== 'authenticated' && AUTH_PAGES.some((path) => isUnder(pathname, path))
  const menuId = useId()
  const toggleRef = useRef<HTMLButtonElement>(null)
  const [menuOpen, setMenuOpen] = useState(false)
  const [menuPath, setMenuPath] = useState(pathname)
  if (pathname !== menuPath) {
    setMenuPath(pathname)
    if (menuOpen) setMenuOpen(false)
  }

  useEffect(() => {
    if (!menuOpen) return
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setMenuOpen(false)
        toggleRef.current?.focus()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [menuOpen])

  const closeMenu = () => setMenuOpen(false)

  async function handleSignOut() {
    closeMenu()
    // Önce ana sayfaya: oturum korumalı bir sayfada kapanırsa ProtectedRoute /login'e
    // yönlendirir ve iki gezinti yarışır (kullanıcı bazen giriş sayfasında kalır).
    await navigate('/', { replace: true })
    await signOut()
  }

  // Dar/orta ekranda (< lg) açılır menü kullanılır: 360px'te tek satır (~56px), 900px'te de
  // "Sign out" ikinci satıra düşmez; yapışıklık yalnızca md ve üstündedir.
  return (
    <header className="top-0 z-10 border-b bg-background/85 backdrop-blur md:sticky">
      <nav
        aria-label="Main navigation"
        className="mx-auto flex max-w-6xl flex-wrap items-center gap-2 px-4 py-3 sm:px-6 lg:flex-nowrap"
      >
        <Link to="/" className="font-display text-2xl font-bold tracking-tight" onClick={closeMenu}>
          Get<span className="text-primary">In</span>
        </Link>
        <span className="flex-1 lg:hidden" />
        <div className="flex items-center gap-1 lg:order-last">
          <ThemeToggle />
          <Button
            ref={toggleRef}
            type="button"
            variant="ghost"
            size="icon"
            className="lg:hidden"
            aria-expanded={menuOpen}
            aria-controls={menuId}
            aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            onClick={() => setMenuOpen((open) => !open)}
          >
            {menuOpen ? <X aria-hidden /> : <Menu aria-hidden />}
          </Button>
        </div>

        <div
          id={menuId}
          className={
            menuOpen
              ? 'flex w-full flex-col items-stretch gap-1 border-t pt-3 lg:ml-auto lg:w-auto lg:flex-row lg:flex-nowrap lg:items-center lg:border-t-0 lg:pt-0'
              : 'hidden lg:ml-auto lg:flex lg:flex-row lg:flex-nowrap lg:items-center lg:gap-1'
          }
        >
          {!hideBrowseLinks && (
            <>
              <NavItem to="/discover" onSelect={closeMenu}>
                Discover
              </NavItem>
              <NavItem to="/clubs" onSelect={closeMenu}>
                Clubs
              </NavItem>
            </>
          )}
          {/* Oturum doğrulanırken (loading) yanlış düğmeler görünmesin diye hiçbiri gösterilmez. */}
          {status === 'anonymous' && (
            <>
              <NavItem to="/login" onSelect={closeMenu}>
                Sign in
              </NavItem>
              <NavItem to="/register" onSelect={closeMenu}>
                Sign up
              </NavItem>
            </>
          )}
          {status === 'authenticated' && (
            <>
              {user?.isModerator && (
                <NavItem to="/moderation" onSelect={closeMenu}>
                  Moderation
                </NavItem>
              )}
              <NavItem to="/listings/new" onSelect={closeMenu}>
                Create listing
              </NavItem>
              {/* PO kararı (#166): "My listings" ve "My requests" menüden kalktı; sayfalar duruyor ve
                  "My activities" sayfasından bağlanıyor. */}
              <NavItem to="/my-activities" also={['/my-listings', '/my-requests']} onSelect={closeMenu}>
                My activities
              </NavItem>
              {/* WCAG 2.5.3 (#54): erişilebilir ad görünen metinle başlar ("Notifications 3 unread"). */}
              <NavItem to="/notifications" onSelect={closeMenu}>
                Notifications
                {unread !== null && unread > 0 && (
                  <>
                    {' '}
                    {/* Düğme turuncuyken rozet ters renge döner, yoksa zeminde kaybolur. `key`: sayı
                        değişince rozet yeniden belirir; dar ekranda menü her açıldığında oynamasın
                        diye yalnızca `lg` ve üstünde. */}
                    <span
                      key={unread}
                      className={`rounded-full lg:animate-pop px-1.5 text-xs ${
                        onNotifications
                          ? 'bg-primary-foreground text-primary'
                          : 'bg-primary text-primary-foreground'
                      }`}
                    >
                      {unread}
                    </span>
                    {' '}
                    <span className="sr-only">unread</span>
                  </>
                )}
              </NavItem>
              <NavItem to="/profile" onSelect={closeMenu}>
                Profile
              </NavItem>
              <Button
                variant="ghost"
                size="sm"
                className="justify-start lg:justify-center lg:px-3"
                onClick={handleSignOut}
              >
                Sign out
              </Button>
            </>
          )}
        </div>
      </nav>
    </header>
  )
}
