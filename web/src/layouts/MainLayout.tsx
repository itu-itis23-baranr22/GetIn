import { Outlet } from 'react-router'
import Footer from '@/components/Footer'
import Navbar from '@/components/Navbar'

/** Tüm sayfaların ortak iskeleti: üstte navbar, ortada sayfa içeriği, altta footer. */
export default function MainLayout() {
  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />
      <main className="mx-auto w-full max-w-6xl flex-1 px-6">
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}
