import { apiFetch } from '@/lib/api'
import { API_PREFIX } from '@/lib/env'

/** Bildirim uçları (backend: app/api/routers/notifications.py, app/schemas/notification.py; #42). */

export type NotificationType =
  | 'join_request_received'
  | 'membership_request_received'
  | 'join_request_approved'
  | 'join_request_rejected'
  | 'join_request_expired'
  | 'join_request_waitlisted'
  | 'waitlist_offer'
  | 'waitlist_offer_expired'
  | 'participant_removed'
  | 'participant_left'
  | 'listing_changed'
  | 'listing_cancelled'
  | 'participants_needed'
  | 'listing_removed'
  | 'new_message'
  | 'activity_reminder'
  | 'rating_window_opened'
  | 'marked_no_show'
  | 'dispute_decided'
  | 'club_request_decided'
  | 'content_under_review'
  | 'content_restored'
  | 'content_removed'
  | 'account_suspended'

export interface AppNotification {
  id: string
  type: NotificationType
  title: string
  body: string
  target: { listingId: string | null; clubId: string | null; joinRequestId: string | null }
  readAt: string | null
  createdAt: string
}

export interface NotificationPage {
  page: number
  pageSize: number
  totalItems: number
  /** Her zaman tüm okunmamışları sayar (sayfadan bağımsız). */
  unreadCount: number
  items: AppNotification[]
}

export const NOTIFICATIONS_PAGE_SIZE = 20

export function getNotifications(
  options: { unreadOnly?: boolean; page?: number; pageSize?: number } = {},
): Promise<NotificationPage> {
  const search = new URLSearchParams()
  if (options.unreadOnly) search.set('unreadOnly', 'true')
  search.set('page', String(options.page ?? 1))
  search.set('pageSize', String(options.pageSize ?? NOTIFICATIONS_PAGE_SIZE))
  return apiFetch<NotificationPage>(`${API_PREFIX}/notifications?${search.toString()}`)
}

export function markNotificationRead(notificationId: string): Promise<void> {
  return apiFetch<void>(`${API_PREFIX}/notifications/${encodeURIComponent(notificationId)}/read`, {
    method: 'POST',
  })
}

export function markAllNotificationsRead(): Promise<void> {
  return apiFetch<void>(`${API_PREFIX}/notifications/read-all`, { method: 'POST' })
}

// Okundu işaretlenince (ör. bildirimler sayfasında) navbar'daki okunmamış sayısı da yenilensin diye
// küçük bir yayın: yeni bir context gerekmez.
const listeners = new Set<() => void>()

export function onNotificationsChanged(listener: () => void): () => void {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

export function notifyNotificationsChanged() {
  for (const listener of listeners) listener()
}
