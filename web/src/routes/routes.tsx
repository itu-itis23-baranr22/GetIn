import type { RouteObject } from 'react-router'
import MainLayout from '@/layouts/MainLayout'
import HomePage from '@/pages/HomePage'
import LoginPage from '@/pages/LoginPage'
import NotFoundPage from '@/pages/NotFoundPage'
import PublicProfilePage from '@/pages/PublicProfilePage'
import ProfileEditPage from '@/pages/ProfileEditPage'
import ProfilePage from '@/pages/ProfilePage'
import RegisterPage from '@/pages/RegisterPage'
import ForgotPasswordPage from '@/pages/ForgotPasswordPage'
import PrivacyPage from '@/pages/PrivacyPage'
import ResetPasswordPage from '@/pages/ResetPasswordPage'
import ClubPage from '@/pages/clubs/ClubPage'
import ClubsPage from '@/pages/clubs/ClubsPage'
import NewClubPage from '@/pages/clubs/NewClubPage'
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
          { path: 'clubs/new', element: <NewClubPage /> },
        ],
      },
      // Şifre sıfırlama linki e-postadan gelir; oturum açık olsun olmasın açılabilir.
      { path: 'reset-password', element: <ResetPasswordPage /> },
      // Kulüp listesi ve sayfası herkese açık (FR-17); üyelik işlemleri oturum ister.
      { path: 'clubs', element: <ClubsPage /> },
      { path: 'clubs/:clubId', element: <ClubPage /> },
      { path: 'privacy', element: <PrivacyPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]
