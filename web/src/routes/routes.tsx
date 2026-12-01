import type { RouteObject } from 'react-router'
import MainLayout from '@/layouts/MainLayout'
import ComingSoonPage from '@/pages/ComingSoonPage'
import HomePage from '@/pages/HomePage'
import LoginPage from '@/pages/LoginPage'
import NotFoundPage from '@/pages/NotFoundPage'
import PublicProfilePage from '@/pages/PublicProfilePage'
import ProfileEditPage from '@/pages/ProfileEditPage'
import ProfilePage from '@/pages/ProfilePage'
import RegisterPage from '@/pages/RegisterPage'
import GuestRoute from '@/routes/GuestRoute'
import ProtectedRoute from '@/routes/ProtectedRoute'

/**
 * Uygulama rotaları. Yeni sayfa eklerken MainLayout'un children'ına ekleyin:
 * herkese açık sayfalar doğrudan, giriş gerektirenler ProtectedRoute altına.
 * `/forgot-password` şimdilik yer tutucu; şifre sıfırlama ekranları ayrı bir işte gelecek.
 */
export const routes: RouteObject[] = [
  {
    element: <MainLayout />,
    children: [
      { index: true, element: <HomePage /> },
      {
        element: <GuestRoute />,
        children: [
          { path: 'login', element: <LoginPage /> },
          { path: 'register', element: <RegisterPage /> },
        ],
      },
      {
        element: <ProtectedRoute />,
        children: [
          { path: 'profile', element: <ProfilePage /> },
          { path: 'profile/edit', element: <ProfileEditPage /> },
          { path: 'users/:userId', element: <PublicProfilePage /> },
        ],
      },
      { path: 'forgot-password', element: <ComingSoonPage title="Reset your password" /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]
