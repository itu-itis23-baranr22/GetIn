import type { RouteObject } from 'react-router'
import MainLayout from '@/layouts/MainLayout'
import HomePage from '@/pages/HomePage'
import LoginPage from '@/pages/LoginPage'
import MessageBoardPage from '@/pages/MessageBoardPage'
import NotFoundPage from '@/pages/NotFoundPage'
import PublicProfilePage from '@/pages/PublicProfilePage'
import ProfileEditPage from '@/pages/ProfileEditPage'
import ProfilePage from '@/pages/ProfilePage'
import RegisterPage from '@/pages/RegisterPage'
import ForgotPasswordPage from '@/pages/ForgotPasswordPage'
import PrivacyPage from '@/pages/PrivacyPage'
import ResetPasswordPage from '@/pages/ResetPasswordPage'
import GuestRoute from '@/routes/GuestRoute'
import ProtectedRoute from '@/routes/ProtectedRoute'

/**
 * Uygulama rotaları. Yeni sayfa eklerken MainLayout'un children'ına ekleyin:
 * herkese açık sayfalar doğrudan, giriş gerektirenler ProtectedRoute altına.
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
          { path: 'forgot-password', element: <ForgotPasswordPage /> },
        ],
      },
      {
        element: <ProtectedRoute />,
        children: [
          { path: 'profile', element: <ProfilePage /> },
          { path: 'profile/edit', element: <ProfileEditPage /> },
          { path: 'users/:userId', element: <PublicProfilePage /> },
          { path: 'listings/:listingId/board', element: <MessageBoardPage /> },
        ],
      },
      // Şifre sıfırlama linki e-postadan gelir; oturum açık olsun olmasın açılabilir.
      { path: 'reset-password', element: <ResetPasswordPage /> },
      { path: 'privacy', element: <PrivacyPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]
