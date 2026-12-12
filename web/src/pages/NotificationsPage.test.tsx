import { act, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { AppNotification } from '@/lib/notifications-api'
import { LISTING_ID, othersListing } from '@/test/listings'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

/** Navbar'ın okunmamış sayısı için attığı istek. */
const NAVBAR = 'GET /notifications?unreadOnly=true&page=1&pageSize=1'
const N1 = '11111111-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
const N2 = '22222222-aaaa-4aaa-8aaa-aaaaaaaaaaaa'

function notification(overrides: Partial<AppNotification> = {}): AppNotification {
  return {
    id: N1,
    type: 'join_request_approved',
    title: 'Request approved',
    body: 'You can join “Belgrad Forest walk”.',
    target: { listingId: LISTING_ID, clubId: null, joinRequestId: null },
    readAt: null,
    createdAt: '2026-12-08T10:00:00+03:00',
    ...overrides,
  }
}

const page = (items: AppNotification[], unreadCount: number, totalItems = items.length, n = 1) => ({
  page: n,
  pageSize: 20,
  totalItems,
  unreadCount,
  items,
})

/** `pages` sırayla döner: her işlemden sonra liste yeniden istenir (son sayfa tekrarlanır). */
async function open(pages: ReturnType<typeof page>[], extra: Parameters<typeof stubApi>[0] = {}) {
  let call = 0
  startSignedIn()
  const fetchMock = stubApi({
    'GET /users/me': jsonResponse(USER),
    // Navbar'ın okunmamış sayısı isteği ayrı tutulur; sayfanın istek sırasını bozmasın.
    [NAVBAR]: () => jsonResponse(page([], pages[Math.min(call, pages.length - 1)].unreadCount)),
    'GET /notifications': () => jsonResponse(pages[Math.min(call++, pages.length - 1)]),
    ...extra,
  })
  const router = renderApp('/notifications')
  await screen.findByRole('heading', { name: 'Notifications' })
  return { fetchMock, router }
}

const card = (title: string) => screen.getByText(title).closest('li') as HTMLElement
const posts = (fetchMock: ReturnType<typeof stubApi>) =>
  fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST').map(([url]) => String(url))

describe('NotificationsPage', () => {
  it('giriş yapmamış ziyaretçi girişe yönlendirilir', async () => {
    stubApi({})
    renderApp('/notifications')
    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
  })

  it('US-22-S1: onay bildirimini okunmamış olarak gösterir, ilana bağlantı verir', async () => {
    const { fetchMock } = await open([
      page([notification(), notification({ id: N2, title: 'Listing changed', readAt: '2026-12-07T10:00:00+03:00' })], 1),
    ])

    expect(await screen.findByText('1 unread')).toBeInTheDocument()
    expect(within(card('Request approved')).getByText('(unread)')).toBeInTheDocument()
    expect(within(card('Listing changed')).queryByText('(unread)')).not.toBeInTheDocument()
    expect(within(card('Request approved')).getByRole('link', { name: 'View listing' })).toHaveAttribute(
      'href',
      `/listings/${LISTING_ID}`,
    )
    const url = String(
      fetchMock.mock.calls.find(([u]) => String(u).includes('/notifications?page='))![0],
    )
    expect(url).toContain('page=1')
    expect(url).toContain('pageSize=20')
  })

  it('tek bildirimi okundu işaretler', async () => {
    const { fetchMock } = await open(
      [page([notification()], 1), page([notification({ readAt: '2026-12-08T11:00:00+03:00' })], 0)],
      { [`POST /notifications/${N1}/read`]: () => new Response(null, { status: 204 }) },
    )

    await userEvent.click(await screen.findByRole('button', { name: 'Mark “Request approved” as read' }))

    expect(await screen.findByText('You are all caught up.')).toBeInTheDocument()
    expect(posts(fetchMock)).toEqual([expect.stringContaining(`/notifications/${N1}/read`)])
  })

  it('tümünü okundu yapar; okunmamış yoksa düğme kapalıdır', async () => {
    const { fetchMock } = await open(
      [
        page([notification(), notification({ id: N2, title: 'Listing changed' })], 2),
        page([notification({ readAt: 'x' }), notification({ id: N2, title: 'Listing changed', readAt: 'x' })], 0),
      ],
      { 'POST /notifications/read-all': () => new Response(null, { status: 204 }) },
    )
    await screen.findByText('2 unread')

    await userEvent.click(screen.getByRole('button', { name: 'Mark all as read' }))

    expect(await screen.findByText('You are all caught up.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Mark all as read' })).toBeDisabled()
    expect(posts(fetchMock)).toEqual([expect.stringContaining('/notifications/read-all')])
  })

  it('ilana giderken okunmamış bildirimi okundu sayar', async () => {
    const { fetchMock } = await open([page([notification()], 1)], {
      [`POST /notifications/${N1}/read`]: () => new Response(null, { status: 204 }),
      [`GET /listings/${LISTING_ID}`]: jsonResponse(othersListing()),
    })

    await userEvent.click(await screen.findByRole('link', { name: 'View listing' }))

    expect(await screen.findByRole('heading', { name: 'Belgrad Forest walk' })).toBeInTheDocument()
    expect(posts(fetchMock)).toEqual([expect.stringContaining(`/notifications/${N1}/read`)])
  })

  it('ilana bağlı olmayan bildirimde bağlantı yoktur', async () => {
    await open([page([notification({ target: { listingId: null, clubId: null, joinRequestId: null } })], 1)])
    await screen.findByText('Request approved')
    expect(screen.queryByRole('link', { name: 'View listing' })).not.toBeInTheDocument()
  })

  it('"Unread" filtresi yalnızca okunmamışları ister', async () => {
    const { fetchMock } = await open([page([], 0)])
    await screen.findByText('No notifications yet.')

    await userEvent.click(screen.getByRole('button', { name: 'Unread' }))

    expect(await screen.findByText('No unread notifications.')).toBeInTheDocument()
    expect(String(fetchMock.mock.calls.at(-1)![0])).toContain('unreadOnly=true')
  })

  it('sayfalama backend’deki gibi (20’şer)', async () => {
    const many = Array.from({ length: 20 }, (_, i) =>
      notification({ id: `${i}`.padStart(8, '0') + '-bbbb-4bbb-8bbb-bbbbbbbbbbbb', title: `Note ${i}` }),
    )
    const { fetchMock } = await open([page(many, 3, 21), page([notification({ title: 'Last one' })], 3, 21, 2)])

    expect(await screen.findByText('Page 1 of 2')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Next' }))

    expect(await screen.findByText('Last one')).toBeInTheDocument()
    expect(String(fetchMock.mock.calls.at(-1)![0])).toContain('page=2')
  })

  it('işlem sürerken düğmeler kilitlidir', async () => {
    let answer!: (response: Response) => void
    const { fetchMock } = await open([page([notification()], 1)], {
      'POST /notifications/read-all': () => new Promise<Response>((resolve) => (answer = resolve)),
    })

    await userEvent.click(await screen.findByRole('button', { name: 'Mark all as read' }))
    expect(screen.getByRole('button', { name: 'Mark all as read' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Mark “Request approved” as read' })).toBeDisabled()
    await act(async () => answer(new Response(null, { status: 204 })))

    expect(posts(fetchMock)).toHaveLength(1)
  })

  it('işlem hatasında mesajı gösterir', async () => {
    await open([page([notification()], 1)], {
      [`POST /notifications/${N1}/read`]: problem(404, 'NOT_FOUND', 'This notification does not exist.'),
    })

    await userEvent.click(await screen.findByRole('button', { name: 'Mark “Request approved” as read' }))

    expect(await screen.findByText('This notification does not exist.')).toBeInTheDocument()
  })

  it('filtre değişince eski isteğin geç gelen yanıtı yeni listeyi ezmez', async () => {
    let answerFirst!: (response: Response) => void
    let calls = 0
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [NAVBAR]: jsonResponse(page([], 1)),
      // 1. istek (All) bekletilir; 2. istek (Unread) hemen döner.
      'GET /notifications': () => {
        calls += 1
        return calls > 1
          ? jsonResponse(page([notification({ title: 'Fresh' })], 1))
          : new Promise<Response>((resolve) => (answerFirst = resolve))
      },
    })
    renderApp('/notifications')
    await userEvent.click(await screen.findByRole('button', { name: 'Unread' }))
    expect(await screen.findByText('Fresh')).toBeInTheDocument()

    await act(async () => answerFirst(jsonResponse(page([notification({ title: 'Stale' })], 5))))

    expect(screen.queryByText('Stale')).not.toBeInTheDocument()
    expect(screen.getByText('1 unread')).toBeInTheDocument()
  })

  it('liste alınamazsa hata gösterir', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      'GET /notifications': problem(500, 'INTERNAL_ERROR', 'Something broke.'),
    })
    renderApp('/notifications')
    expect(await screen.findByText('Something broke.')).toBeInTheDocument()
  })
})
