import { Navigate, Outlet, useLocation } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import PageLoader from '@/components/PageLoader'

/** Giriş ve kayıt sayfaları içindir; giriş yapmış kullanıcı profile (ya da geldiği adrese) gönderilir. */
export default function GuestRoute() {
  const { status } = useAuth()
  const location = useLocation()

  if (status === 'loading') return <PageLoader />
  if (status === 'authenticated') {
    const from = (location.state as { from?: string } | null)?.from
    return <Navigate to={from ?? '/profile'} replace />
  }
  return <Outlet />
}
