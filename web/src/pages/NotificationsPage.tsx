import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import PageLoader from '@/components/PageLoader'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { formatStart } from '@/lib/listing-form'
import {
  getNotifications,
  isNotificationGroup,
  markAllNotificationsRead,
  markNotificationRead,
  notifyNotificationsChanged,
  NOTIFICATION_GROUPS,
  NOTIFICATIONS_PAGE_SIZE,
  type AppNotification,
  type NotificationGroup,
  type NotificationPage,
} from '@/lib/notifications-api'
import { errorMessage } from '@/lib/problem'

type Result =
  | { key: string; kind: 'ok'; page: NotificationPage }
  | { key: string; kind: 'error'; message: string }

const TABS: { value: NotificationGroup | null; label: string }[] = [
  { value: null, label: 'All' },
  ...NOTIFICATION_GROUPS,
]

function emptyText(group: NotificationGroup | null, unreadOnly: boolean): string {
  const label = NOTIFICATION_GROUPS.find((item) => item.value === group)?.label
  if (!label) return unreadOnly ? 'No unread notifications.' : 'No notifications yet.'
  return unreadOnly ? `No unread notifications in ${label}.` : `No notifications in ${label} yet.`
}

/** Bildirimin açacağı sayfa: ilan, yoksa kulüp (US-34-S2: üyelik isteği kulüp sayfasında onaylanır). */
function targetLink({ type, target }: AppNotification): { to: string; label: string } | null {
  if (target.listingId) return { to: `/listings/${target.listingId}`, label: 'View listing' }
  if (target.clubId) {
    const label = type === 'membership_request_received' ? 'Review request' : 'View club'
    return { to: `/clubs/${target.clubId}`, label }
  }
  return null
}

/**
 * Uygulama içi bildirimler (US-22): en yeni önce, okundu/okunmadı, ilgili ilana bağlantı.
 * #165: türlere göre gruplar (sekmeler); filtre sunucuda (`?group=`), sekme adreste tutulur.
 */
export default function NotificationsPage() {
  const { user } = useAuth()
  const [params, setParams] = useSearchParams()
  const groupParam = params.get('group')
  const group = isNotificationGroup(groupParam) ? groupParam : null
  const [unreadOnly, setUnreadOnly] = useState(false)
  const [pageNumber, setPageNumber] = useState(1)
  const [reloadToken, setReloadToken] = useState(0)
  const [result, setResult] = useState<Result | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const key = `${user?.id ?? ''}|${group ?? ''}|${unreadOnly}|${pageNumber}`
  const latestKey = useRef(key)
  useEffect(() => {
    latestKey.current = key
  }, [key])

  useEffect(() => {
    let active = true
    getNotifications({
      unreadOnly,
      group: group ?? undefined,
      page: pageNumber,
      pageSize: NOTIFICATIONS_PAGE_SIZE,
    })
      .then((page): Result => ({ key, kind: 'ok', page }))
      .catch((caught: unknown): Result => ({ key, kind: 'error', message: errorMessage(caught) }))
      .then((next) => active && setResult(next))
    return () => {
      active = false
    }
  }, [key, group, unreadOnly, pageNumber, reloadToken])

  async function run(action: () => Promise<void>) {
    if (busy) return
    const startedFor = key
    setBusy(true)
    setActionError(null)
    try {
      await action()
      notifyNotificationsChanged()
      if (latestKey.current === startedFor) setReloadToken((current) => current + 1)
    } catch (caught) {
      if (latestKey.current === startedFor) setActionError(errorMessage(caught))
    } finally {
      setBusy(false)
    }
  }

  /** İlana veya kulübe giderken okunmamış bildirim okundu sayılır; hata gezinmeyi engellemez. */
  function openTarget(notification: AppNotification) {
    if (notification.readAt) return
    markNotificationRead(notification.id)
      .then(notifyNotificationsChanged)
      .catch(() => undefined)
  }

  function changeFilter(next: boolean) {
    setUnreadOnly(next)
    setPageNumber(1)
    setActionError(null)
  }

  /** Sekme değişince 1. sayfaya dönülür. */
  function changeGroup(next: NotificationGroup | null) {
    setParams(next ? { group: next } : {}, { replace: true })
    setPageNumber(1)
    setActionError(null)
  }

  const current = result?.key === key ? result : null
  const unreadCount = current?.kind === 'ok' ? current.page.unreadCount : 0
  // Rozetler sekme yüklenirken de son bilinen sayılarla kalır (sayılar filtreden bağımsız).
  const counts = result?.kind === 'ok' ? result.page : null
  const badge = (tab: NotificationGroup | null) =>
    counts ? (tab ? (counts.unreadByGroup?.[tab] ?? 0) : counts.unreadCount) : 0

  return (
    <section className="mx-auto grid w-full max-w-2xl gap-6 py-12 md:py-20">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="grid gap-2">
          <h1 className="font-display text-4xl font-bold tracking-tight">Notifications</h1>
          {current?.kind === 'ok' && (
            <p className="text-muted-foreground">
              {unreadCount === 0 ? 'You are all caught up.' : `${unreadCount} unread`}
            </p>
          )}
        </div>
        <Button
          variant="outline"
          size="sm"
          disabled={busy || unreadCount === 0}
          onClick={() => run(markAllNotificationsRead)}
        >
          Mark all as read
        </Button>
      </div>

      <div role="group" aria-label="Notification groups" className="flex flex-wrap gap-2">
        {TABS.map((tab) => {
          const selected = group === tab.value
          const count = badge(tab.value)
          return (
            <Button
              key={tab.label}
              size="sm"
              variant={selected ? 'default' : 'outline'}
              aria-pressed={selected}
              onClick={() => changeGroup(tab.value)}
            >
              {/* WCAG 2.5.3 (#54): ad görünen metni içerir ("Messages 3 unread"). */}
              {tab.label}
              {count > 0 && (
                <>
                  {' '}
                  <span
                    className={`rounded-full px-1.5 text-xs ${
                      selected ? 'bg-primary-foreground text-primary' : 'bg-primary text-primary-foreground'
                    }`}
                  >
                    {count}
                  </span>
                  {' '}
                  <span className="sr-only">unread</span>
                </>
              )}
            </Button>
          )
        })}
      </div>

      <div role="group" aria-label="Filter" className="flex flex-wrap gap-2">
        <Button
          size="sm"
          variant={unreadOnly ? 'default' : 'outline'}
          aria-pressed={unreadOnly}
          onClick={() => changeFilter(!unreadOnly)}
        >
          Unread only
        </Button>
      </div>

      {actionError && <Alert>{actionError}</Alert>}

      {!current ? (
        <PageLoader />
      ) : current.kind === 'error' ? (
        <Alert>{current.message}</Alert>
      ) : current.page.items.length === 0 ? (
        <p className="text-muted-foreground">{emptyText(group, unreadOnly)}</p>
      ) : (
        <>
          <ul className="grid gap-3">
            {current.page.items.map((notification) => {
              const unread = notification.readAt === null
              const link = targetLink(notification)
              return (
                <li
                  key={notification.id}
                  className={`relative grid gap-1 rounded-card border p-4 ${
                    unread ? 'border-primary/50 bg-primary/5' : 'bg-card text-card-foreground'
                  }`}
                >
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <p className={unread ? 'font-semibold' : 'font-medium'}>
                      {unread && (
                        <span aria-hidden className="mr-2 inline-block size-2 rounded-full bg-primary" />
                      )}
                      {notification.title}
                      {unread && <span className="sr-only"> (unread)</span>}
                    </p>
                    <span className="text-xs text-muted-foreground">
                      {formatStart(notification.createdAt)}
                    </span>
                  </div>
                  <p className="text-sm text-muted-foreground">{notification.body}</p>
                  <div className="flex flex-wrap gap-3 pt-1">
                    {link && (
                      // `after:inset-0`: kartın tamamı bağlantı gibi tıklanır.
                      <Link
                        to={link.to}
                        onClick={() => openTarget(notification)}
                        className="text-sm font-medium underline underline-offset-4 after:absolute after:inset-0 after:rounded-card"
                      >
                        {link.label}
                      </Link>
                    )}
                    {unread && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => run(() => markNotificationRead(notification.id))}
                        className="relative z-10 text-sm text-muted-foreground underline underline-offset-4 hover:text-foreground disabled:opacity-50"
                      >
                        Mark as read
                        <span className="sr-only">: {notification.title}</span>
                      </button>
                    )}
                  </div>
                </li>
              )
            })}
          </ul>

          {current.page.totalItems > NOTIFICATIONS_PAGE_SIZE && (
            <nav aria-label="Pages" className="flex items-center gap-3 text-sm">
              <Button
                size="sm"
                variant="outline"
                disabled={pageNumber === 1}
                onClick={() => setPageNumber((n) => n - 1)}
              >
                Previous
              </Button>
              <span>
                Page {pageNumber} of {Math.ceil(current.page.totalItems / NOTIFICATIONS_PAGE_SIZE)}
              </span>
              <Button
                size="sm"
                variant="outline"
                disabled={pageNumber * NOTIFICATIONS_PAGE_SIZE >= current.page.totalItems}
                onClick={() => setPageNumber((n) => n + 1)}
              >
                Next
              </Button>
            </nav>
          )}
        </>
      )}
    </section>
  )
}
