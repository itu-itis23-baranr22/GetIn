import { Outlet } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import ForbiddenPage from '@/pages/ForbiddenPage'

/**
 * Yalnızca moderatörler içindir (FR-03). ProtectedRoute'un altında kullanılır: giriş yapmamış
 * kullanıcı oraya kadar gelmez. Moderatör olmayan kullanıcı yönlendirilmez, "erişim yok" görür.
 */
export default function ModeratorRoute() {
  const { user } = useAuth()
  if (!user?.isModerator) return <ForbiddenPage />
  return <Outlet />
}
