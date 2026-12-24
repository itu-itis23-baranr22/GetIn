import type { RouteObject } from 'react-router'
import MainLayout from '@/layouts/MainLayout'
import CreateListingPage from '@/pages/CreateListingPage'
import DiscoverPage from '@/pages/DiscoverPage'
import EditListingPage from '@/pages/EditListingPage'
import HomePage from '@/pages/HomePage'
import ListingDetailPage from '@/pages/ListingDetailPage'
import LoginPage from '@/pages/LoginPage'
import MyActivitiesPage from '@/pages/MyActivitiesPage'
import MyListingsPage from '@/pages/MyListingsPage'
import MyRequestsPage from '@/pages/MyRequestsPage'
import NotificationsPage from '@/pages/NotificationsPage'

import MessageBoardPage from '@/pages/MessageBoardPage'

import NotFoundPage from '@/pages/NotFoundPage'
import StudentVerificationPage from '@/pages/StudentVerificationPage'
import VerifyStudentPage from '@/pages/VerifyStudentPage'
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
import AuditLogPage from '@/pages/moderation/AuditLogPage'
import KeywordsPage from '@/pages/moderation/KeywordsPage'
import ModerationLayout from '@/pages/moderation/ModerationLayout'
import ModerationQueuePage from '@/pages/moderation/ModerationQueuePage'
import SuspendedUsersPage from '@/pages/moderation/SuspendedUsersPage'
import UniversityDomainsPage from '@/pages/moderation/UniversityDomainsPage'
import GuestRoute from '@/routes/GuestRoute'
import ModeratorRoute from '@/routes/ModeratorRoute'
import ProtectedRoute from '@/routes/ProtectedRoute'

/**
 * Uygulama rotaları. Yeni sayfa eklerken MainLayout'un children'ına ekleyin:
 * herkese açık sayfalar doğrudan, giriş gerektirenler ProtectedRoute altına.
 */
export const routes: RouteObject[] = [
  // Giriş sayfası kendi tam ekran düzenini kullanır (navbar ve footer yok).
  {
    element: <GuestRoute />,
    children: [{ path: 'login', element: <LoginPage /> }],
  },
  {
    element: <MainLayout />,
    children: [
      { index: true, element: <HomePage /> },
      {
        element: <GuestRoute />,
        children: [
          { path: 'register', element: <RegisterPage /> },
          { path: 'forgot-password', element: <ForgotPasswordPage /> },
        ],
      },
      {
        element: <ProtectedRoute />,
        children: [
          { path: 'profile', element: <ProfilePage /> },
          { path: 'profile/edit', element: <ProfileEditPage /> },
          { path: 'profile/verify', element: <StudentVerificationPage /> },
          { path: 'users/:userId', element: <PublicProfilePage /> },
          { path: 'listings/new', element: <CreateListingPage /> },
          { path: 'listings/:listingId/edit', element: <EditListingPage /> },

          { path: 'my-listings', element: <MyListingsPage /> },
          { path: 'my-requests', element: <MyRequestsPage /> },
          { path: 'my-activities', element: <MyActivitiesPage /> },
          { path: 'notifications', element: <NotificationsPage /> },

          { path: 'listings/:listingId/board', element: <MessageBoardPage /> },
          { path: 'clubs/new', element: <NewClubPage /> },
          {
            // Yalnızca moderatörler (FR-03); diğer kullanıcılar "Access denied" görür.
            path: 'moderation',
            element: <ModeratorRoute />,
            children: [
              {
                element: <ModerationLayout />,
                children: [
                  { index: true, element: <ModerationQueuePage /> },
                  { path: 'suspended', element: <SuspendedUsersPage /> },
                  { path: 'domains', element: <UniversityDomainsPage /> },
                  { path: 'keywords', element: <KeywordsPage /> },
                  { path: 'audit-log', element: <AuditLogPage /> },
                ],
              },
            ],
          },

        ],
      },
      // Şifre sıfırlama linki e-postadan gelir; oturum açık olsun olmasın açılabilir.
      { path: 'reset-password', element: <ResetPasswordPage /> },
      // Okul e-postasındaki doğrulama linki; giriş yapılmamış bir cihazda da açılabilir.
      { path: 'verify-student', element: <VerifyStudentPage /> },
      // Kulüp listesi ve sayfası herkese açık (FR-17); üyelik işlemleri oturum ister.
      { path: 'clubs', element: <ClubsPage /> },
      { path: 'clubs/:clubId', element: <ClubPage /> },
      { path: 'privacy', element: <PrivacyPage /> },
      // Keşif herkese açık (FR-18); filtreler URL sorgu parametrelerinde.
      { path: 'discover', element: <DiscoverPage /> },
      // İlan detayı herkese açık; tam buluşma noktası yalnızca yetkililere döner (FR-13).
      { path: 'listings/:listingId', element: <ListingDetailPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]
