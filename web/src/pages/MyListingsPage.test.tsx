import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { ListingSummary } from '@/lib/discover'
import { listing } from '@/test/listings'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

const MINE = 'GET /listings'
const NAVBAR = 'GET /notifications?unreadOnly=true&page=1&pageSize=1'

/** `GET /listings` özeti: tam nokta, viewer ve açıklama yok (FR-13). */
function summary(overrides: Partial<ListingSummary> = {}): ListingSummary {
  const { exactLocation: _exact, viewer: _viewer, description: _description, ...rest } = listing()
  void _exact
  void _viewer
  void _description
  return { ...rest, ...overrides } as ListingSummary
}

const page = (items: ListingSummary[], totalItems = items.length, n = 1) => ({
  page: n,
  pageSize: 20,
  totalItems,
  items,
})

const listingUrls = (fetchMock: ReturnType<typeof stubApi>) =>
  fetchMock.mock.calls
    .map(([url]) => new URL(String(url), 'http://x'))
    .filter((url) => url.pathname.endsWith('/listings'))

async function open(answer: (url: URL) => ReturnType<typeof page>) {
  startSignedIn()
  // Yanıt, son `GET /listings` isteğinin sorgusuna göre seçilir.
  const fetchMock = stubApi({
    'GET /users/me': jsonResponse(USER),
    [NAVBAR]: jsonResponse({ page: 1, pageSize: 1, totalItems: 0, unreadCount: 0, items: [] }),
    [MINE]: () => jsonResponse(answer(listingUrls(fetchMock).at(-1)!)),
  })
  const router = renderApp('/my-listings')
  await screen.findByRole('heading', { name: 'My listings' })
  return { fetchMock, router }
}

describe('MyListingsPage (US-35)', () => {
  it('giriş yapmamış ziyaretçi girişe yönlendirilir', async () => {
    const fetchMock = stubApi({})
    renderApp('/my-listings')
    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('kendi ilanlarını organizer=me ile ister ve durumlarıyla listeler', async () => {
    const { fetchMock } = await open(() =>
      page([
        summary({ id: 'l-open', title: 'Forest walk' }),
        summary({ id: 'l-cancelled', title: 'Chess night', status: 'cancelled' }),
      ]),
    )

    const card = await screen.findByRole('article', { name: 'Forest walk' })
    expect(within(card).getByRole('link', { name: 'Forest walk' })).toHaveAttribute('href', '/listings/l-open')
    expect(within(card).getByText('Open')).toBeInTheDocument()
    expect(within(card).getByText('5 places left')).toBeInTheDocument()

    const cancelled = screen.getByRole('article', { name: 'Chess night' })
    expect(within(cancelled).getByText('Cancelled')).toBeInTheDocument()
    expect(within(cancelled).queryByText(/places left/)).not.toBeInTheDocument()

    const url = listingUrls(fetchMock)[0]
    expect(url.searchParams.get('organizer')).toBe('me')
    expect(url.searchParams.has('status')).toBe(false)
    expect(url.searchParams.get('page')).toBe('1')
  })

  it('ilan yoksa mesaj ve "Create a listing" bağlantısı gösterir', async () => {
    await open(() => page([]))

    expect(await screen.findByText(/You have not created any listings yet\./)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Create a listing' })).toHaveAttribute('href', '/listings/new')
    // Başlıktaki düğme boş durumdaki bağlantıyla aynı anda görünmez.
    const main = screen.getByRole('heading', { name: 'My listings' }).closest('section')!
    expect(within(main).getAllByRole('link', { name: /^Create (a )?listing$/ })).toHaveLength(1)
  })

  it('başlıktaki "Create listing" düğmesi ilk yanıt gelene kadar görünmez', async () => {
    startSignedIn()
    let respond!: () => void
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [NAVBAR]: jsonResponse({ page: 1, pageSize: 1, totalItems: 0, unreadCount: 0, items: [] }),
      [MINE]: () =>
        new Promise<Response>((resolve) => {
          respond = () => resolve(jsonResponse(page([summary()])))
        }),
    })
    renderApp('/my-listings')
    const main = (await screen.findByRole('heading', { name: 'My listings' })).closest('section')!
    await waitFor(() => expect(respond).toBeDefined())

    expect(within(main).queryByRole('link', { name: 'Create listing' })).not.toBeInTheDocument()

    act(() => respond())
    expect(await within(main).findByRole('link', { name: 'Create listing' })).toBeInTheDocument()
  })

  it('ilan varken başlıkta "Create listing" düğmesi görünür', async () => {
    await open(() => page([summary()]))

    await screen.findByRole('article', { name: summary().title })
    const main = screen.getByRole('heading', { name: 'My listings' }).closest('section')!
    expect(within(main).getByRole('link', { name: 'Create listing' })).toHaveAttribute(
      'href',
      '/listings/new',
    )
  })

  it('durum filtresi status parametresiyle ister ve ilk sayfaya döner', async () => {
    const { fetchMock } = await open((url) =>
      url.searchParams.get('status') === 'completed'
        ? page([summary({ id: 'l-done', title: 'Old hike', status: 'completed' })])
        : page([summary({ title: 'Forest walk' })]),
    )
    await screen.findByRole('article', { name: 'Forest walk' })
    const filters = screen.getByRole('group', { name: 'Filter by status' })
    expect(within(filters).getByRole('button', { name: 'All' })).toHaveAttribute('aria-pressed', 'true')

    await userEvent.click(within(filters).getByRole('button', { name: 'Completed' }))

    expect(await screen.findByRole('article', { name: 'Old hike' })).toBeInTheDocument()
    expect(screen.queryByRole('article', { name: 'Forest walk' })).not.toBeInTheDocument()
    expect(within(filters).getByRole('button', { name: 'Completed' })).toHaveAttribute('aria-pressed', 'true')
    const url = listingUrls(fetchMock).at(-1)!
    expect(url.searchParams.get('organizer')).toBe('me')
    expect(url.searchParams.get('status')).toBe('completed')
    expect(url.searchParams.get('page')).toBe('1')
  })

  it('filtrede sonuç yoksa duruma özel mesaj gösterir', async () => {
    await open((url) => (url.searchParams.has('status') ? page([]) : page([summary()])))
    await screen.findByRole('article', { name: 'Belgrad Forest walk' })

    await userEvent.click(screen.getByRole('button', { name: 'Cancelled' }))

    expect(await screen.findByText(/You have no listings with the status “Cancelled”\./)).toBeInTheDocument()
  })

  it('sayfalama: 20’den fazla ilanda sonraki sayfayı ister', async () => {
    const many = Array.from({ length: 20 }, (_, i) => summary({ id: `l-${i}`, title: `Walk ${i}` }))
    const { fetchMock } = await open((url) =>
      url.searchParams.get('page') === '2' ? page(many.slice(0, 5), 25, 2) : page(many, 25),
    )

    expect(await screen.findByText('Page 1 of 2')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Next' }))

    expect(await screen.findByText('Page 2 of 2')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Next' })).toBeDisabled()
    expect(listingUrls(fetchMock).at(-1)!.searchParams.get('page')).toBe('2')
  })

  it('sonraki sayfa boş gelirse (ör. ilan başka sekmede iptal edildi) ilk sayfaya döner', async () => {
    const many = Array.from({ length: 20 }, (_, i) => summary({ id: `l-${i}`, title: `Walk ${i}` }))
    let total = 21
    const { fetchMock } = await open((url) =>
      url.searchParams.get('page') === '2' ? page([], total, 2) : page(many, total),
    )
    await screen.findByText('Page 1 of 2')
    total = 20 // 21. ilan bu arada iptal edildi: 2. sayfa artık boş.

    await userEvent.click(screen.getByRole('button', { name: 'Next' }))

    await waitFor(() => expect(listingUrls(fetchMock).at(-1)!.searchParams.get('page')).toBe('1'))
    expect(await screen.findByRole('article', { name: 'Walk 0' })).toBeInTheDocument()
    expect(screen.queryByText(/You have not created any listings yet/)).not.toBeInTheDocument()
    expect(listingUrls(fetchMock).map((url) => url.searchParams.get('page'))).toEqual(['1', '2', '1'])
  })

  it('filtre değişince eski isteğin geç gelen yanıtı yeni listeyi ezmez', async () => {
    let answerAll!: (response: Response) => void
    let calls = 0
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [NAVBAR]: jsonResponse({ page: 1, pageSize: 1, totalItems: 0, unreadCount: 0, items: [] }),
      // 1. istek (All) bekletilir; 2. istek (Draft) hemen döner.
      [MINE]: () =>
        ++calls === 1
          ? new Promise<Response>((resolve) => (answerAll = resolve))
          : jsonResponse(page([summary({ title: 'Draft one', status: 'draft' })])),
    })
    renderApp('/my-listings')
    await userEvent.click(await screen.findByRole('button', { name: 'Draft' }))
    expect(await screen.findByRole('article', { name: 'Draft one' })).toBeInTheDocument()

    await act(async () => answerAll(jsonResponse(page([summary({ title: 'Stale' })]))))

    expect(screen.queryByRole('article', { name: 'Stale' })).not.toBeInTheDocument()
  })

  it('liste alınamazsa hata gösterir', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [NAVBAR]: jsonResponse({ page: 1, pageSize: 1, totalItems: 0, unreadCount: 0, items: [] }),
      [MINE]: problem(500, 'INTERNAL_ERROR', 'Something broke.'),
    })
    renderApp('/my-listings')
    expect(await screen.findByText('Something broke.')).toBeInTheDocument()
  })
})
