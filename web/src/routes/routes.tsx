import type { RouteObject } from 'react-router'
import MainLayout from '@/layouts/MainLayout'
import CreateListingPage from '@/pages/CreateListingPage'
import EditListingPage from '@/pages/EditListingPage'
import HomePage from '@/pages/HomePage'
import ListingDetailPage from '@/pages/ListingDetailPage'
import LoginPage from '@/pages/LoginPage'
import MyRequestsPage from '@/pages/MyRequestsPage'
import NotificationsPage from '@/pages/NotificationsPage'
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
          { path: 'listings/new', element: <CreateListingPage /> },
          { path: 'listings/:listingId/edit', element: <EditListingPage /> },
          { path: 'my-requests', element: <MyRequestsPage /> },
          { path: 'notifications', element: <NotificationsPage /> },
        ],
      },
      // Şifre sıfırlama linki e-postadan gelir; oturum açık olsun olmasın açılabilir.
      { path: 'reset-password', element: <ResetPasswordPage /> },
      { path: 'privacy', element: <PrivacyPage /> },
      // İlan detayı herkese açık; tam buluşma noktası yalnızca yetkililere döner (FR-13).
      { path: 'listings/:listingId', element: <ListingDetailPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]
