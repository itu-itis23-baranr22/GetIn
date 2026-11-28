import type { RouteObject } from 'react-router'
import MainLayout from '@/layouts/MainLayout'
import ComingSoonPage from '@/pages/ComingSoonPage'
import HomePage from '@/pages/HomePage'
import NotFoundPage from '@/pages/NotFoundPage'

/**
 * Uygulama rotaları. Yeni sayfa eklerken MainLayout'un children'ına ekleyin.
 * Giriş/kayıt şimdilik yer tutucu; kendi issue'larında gerçek sayfalarla değişecek.
 */
export const routes: RouteObject[] = [
  {
    element: <MainLayout />,
    children: [
      { index: true, element: <HomePage /> },
      { path: 'giris', element: <ComingSoonPage title="Giriş yap" /> },
      { path: 'kayit', element: <ComingSoonPage title="Kayıt ol" /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]
