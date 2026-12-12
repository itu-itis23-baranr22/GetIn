import { useEffect, useState } from 'react'
import { useLocation } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import { getNotifications, onNotificationsChanged } from '@/lib/notifications-api'

/**
 * Navbar için okunmamış bildirim sayısı (US-22). Giriş yapılınca, sayfa değişince ve bildirimler
 * okundu işaretlenince yenilenir. Alınamazsa sayı gösterilmez. Sonuç kullanıcıya bağlıdır: hesap
 * değişince ya da çıkış yapılınca eski hesabın sayısı gösterilmez.
 */
export function useUnreadCount(): number | null {
  const { status, user } = useAuth()
  const { pathname } = useLocation()
  const userId = status === 'authenticated' ? (user?.id ?? null) : null
  const [result, setResult] = useState<{ userId: string; count: number } | null>(null)
  const [changes, setChanges] = useState(0)

  useEffect(() => onNotificationsChanged(() => setChanges((current) => current + 1)), [])

  useEffect(() => {
    if (!userId) return
    let active = true
    getNotifications({ unreadOnly: true, pageSize: 1 })
      .then((page) => active && setResult({ userId, count: page.unreadCount }))
      .catch(() => undefined) // Sayı alınamazsa önceki (aynı hesabın) değeri kalır.
    return () => {
      active = false
    }
  }, [userId, pathname, changes])

  return userId && result?.userId === userId ? result.count : null
}
