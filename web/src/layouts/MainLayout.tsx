import { useEffect } from 'react'
import { Outlet, useLocation, useNavigationType } from 'react-router'
import Footer from '@/components/Footer'
import Navbar from '@/components/Navbar'

/** Tüm sayfaların ortak iskeleti: üstte navbar, ortada sayfa içeriği, altta footer. */
export default function MainLayout() {
  const { pathname } = useLocation()
  const navigationType = useNavigationType()
  useEffect(() => {
    // Yeni sayfada üstten başla; tarayıcının geri/ileri (POP) gezintisinde eski konumu koru.
    if (navigationType === 'POP') return
    try {
      window.scrollTo(0, 0)
    } catch {
      // jsdom does not implement window.scrollTo
    }
  }, [pathname, navigationType])

  return (
    <div className="flex min-h-screen flex-col">
      {/* Klavye kullanıcısı menüyü atlayıp doğrudan sayfa içeriğine geçebilsin (#54). */}
      <a
        href="#main-content"
        className="sr-only rounded-xl bg-card text-sm font-medium text-card-foreground focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:px-4 focus:py-2 focus:shadow-lg focus:ring-2 focus:ring-ring"
      >
        Skip to main content
      </a>
      <Navbar />
      <main id="main-content" tabIndex={-1} className="mx-auto w-full max-w-6xl flex-1 px-6 outline-none">
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}
