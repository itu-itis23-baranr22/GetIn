import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { ListingSummary } from '@/lib/discover'
import type { ListingStatus } from '@/lib/listings-api'
import type { JoinRequest } from '@/lib/participation-api'
import { joinRequest, listing } from '@/test/listings'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

const NAVBAR = 'GET /notifications?unreadOnly=true&page=1&pageSize=1'

/** `GET /listings?organizer=me` özeti (tam nokta, viewer ve açıklama yok). */
function mine(id: string, title: string, startTime: string, status: ListingStatus = 'open'): ListingSummary {
  const { exactLocation: _exact, viewer: _viewer, description: _description, ...rest } = listing()
  void _exact
  void _viewer
  void _description
  return { ...rest, id, title, startTime, status } as ListingSummary
}

/** Başkasının ilanına gönderilmiş istek. */
function request(
  id: string,
  listingId: string,
  title: string,
  startTime: string,
  listingStatus: ListingStatus,
  overrides: Partial<JoinRequest> = {},
): JoinRequest {
  return joinRequest({ id, listing: { id: listingId, title, startTime, status: listingStatus }, ...overrides })
}

const pageOf = <T,>(items: T[], totalItems = items.length, page = 1) => ({
  page,
  pageSize: 100,
  totalItems,
  items,
})

type Answer<T> = (url: URL) => ReturnType<typeof pageOf<T>> | Response

const respond = (answer: ReturnType<typeof pageOf> | Response) =>
  answer instanceof Response ? answer : jsonResponse(answer)

const callsTo = (fetchMock: ReturnType<typeof stubApi>, path: string) =>
  fetchMock.mock.calls
    .map(([url]) => new URL(String(url), 'http://x'))
    .filter((url) => url.pathname.endsWith(path))

async function open(
  listings: Answer<ListingSummary>,
  requests: Answer<JoinRequest>,
  path = '/my-activities',
) {
  startSignedIn()
  // Yanıt, ilgili uca giden son isteğin sorgusuna (sayfa numarasına) göre seçilir.
  const fetchMock: ReturnType<typeof stubApi> = stubApi({
    'GET /users/me': jsonResponse(USER),
    [NAVBAR]: jsonResponse({ page: 1, pageSize: 1, totalItems: 0, unreadCount: 0, items: [] }),
    'GET /listings': () => respond(listings(callsTo(fetchMock, '/listings').at(-1)!)),
    'GET /users/me/join-requests': () =>
      respond(requests(callsTo(fetchMock, '/users/me/join-requests').at(-1)!)),
  })
  const router = renderApp(path)
  await screen.findByRole('heading', { name: 'My activities' })
  return { fetchMock, router }
}

const section = (name: 'Upcoming' | 'Past' | 'Cancelled') => screen.getByRole('region', { name })
const titlesIn = (name: 'Upcoming' | 'Past' | 'Cancelled') =>
  within(section(name))
    .queryAllByRole('article')
    .map((item) => item.getAttribute('aria-label'))

const MIXED = {
  listings: [
    mine('l-football', 'Football match', '2027-01-20T18:00:00+03:00'),
    mine('l-review', 'Night ride', '2027-01-12T21:00:00+03:00', 'under_review'),
    mine('l-done', 'Chess night', '2026-12-01T19:00:00+03:00', 'completed'),
    mine('l-draft', 'Draft idea', '2027-02-01T10:00:00+03:00', 'draft'),
  ],
  requests: [
    request('r-approved', 'o-hike', 'Belgrad Forest walk', '2027-01-10T09:00:00+03:00', 'open', {
      status: 'approved',
    }),
    request('r-pending', 'o-climb', 'Bouldering', '2027-01-15T10:00:00+03:00', 'open'),
    request('r-wait', 'o-concert', 'Jazz concert', '2027-01-25T20:00:00+03:00', 'full', {
      status: 'waitlisted',
      waitlistPosition: 2,
    }),
    request('r-offer', 'o-games', 'Board games', '2027-01-11T19:00:00+03:00', 'open', {
      status: 'offered',
      offer: { offeredAt: '2027-01-08T10:00:00+03:00', expiresAt: '2027-01-09T10:00:00+03:00' },
    }),
    request('r-past', 'o-trip', 'Bursa trip', '2026-12-10T08:00:00+03:00', 'completed', {
      status: 'approved',
    }),
    request('r-cancelled', 'o-cycle', 'Coastal ride', '2026-12-20T09:00:00+03:00', 'cancelled', {
      status: 'approved',
    }),
  ],
}

describe('MyActivitiesPage (#166)', () => {
  it('giriş yapmamış ziyaretçi girişe yönlendirilir', async () => {
    const fetchMock = stubApi({})
    renderApp('/my-activities')
    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('yaklaşan ve geçmiş etkinlikleri ilan durumuna göre ayırır, sıralar ve etiketler', async () => {
    const { fetchMock } = await open(
      () => pageOf(MIXED.listings),
      () => pageOf(MIXED.requests),
    )

    await screen.findByRole('article', { name: 'Football match' })
    // Yaklaşanlar en yakın önce; taslak gösterilmez.
    expect(titlesIn('Upcoming')).toEqual([
      'Belgrad Forest walk',
      'Board games',
      'Night ride',
      'Bouldering',
      'Football match',
      'Jazz concert',
    ])
    // Geçmişler yalnızca tamamlananlar; iptal edilen etkinlikler ayrı "Cancelled" bölümünde.
    expect(titlesIn('Past')).toEqual(['Bursa trip', 'Chess night'])
    expect(titlesIn('Cancelled')).toEqual(['Coastal ride'])
    expect(screen.queryByText('Draft idea')).not.toBeInTheDocument()

    const item = (name: string) => screen.getByRole('article', { name })
    expect(within(item('Football match')).getByText('You organize')).toBeInTheDocument()
    expect(within(item('Night ride')).getByText(/Under review/)).toBeInTheDocument()
    expect(within(item('Belgrad Forest walk')).getByText('Approved')).toBeInTheDocument()
    expect(within(item('Bouldering')).getByText('Waiting for approval')).toBeInTheDocument()
    expect(within(item('Jazz concert')).getByText('Waitlisted')).toBeInTheDocument()
    expect(within(item('Jazz concert')).getByText(/#2 on the waitlist/)).toBeInTheDocument()
    expect(within(item('Board games')).getByText('Spot offered')).toBeInTheDocument()
    expect(within(item('Board games')).getByText(/Confirm before/)).toBeInTheDocument()
    expect(within(item('Board games')).getByRole('link', { name: 'Respond to the offer' })).toHaveAttribute(
      'href',
      '/my-requests',
    )
    expect(within(item('Chess night')).getByText('You organize')).toBeInTheDocument()
    expect(within(item('Chess night')).getByText('Completed')).toBeInTheDocument()
    expect(within(item('Bursa trip')).getByText('Completed')).toBeInTheDocument()
    expect(within(item('Coastal ride')).getByText('Cancelled')).toBeInTheDocument()
    expect(within(item('Coastal ride')).queryByText('Approved')).not.toBeInTheDocument()

    // Öğeler ilan sayfasına gider.
    expect(within(item('Bursa trip')).getByRole('link', { name: 'Bursa trip' })).toHaveAttribute(
      'href',
      '/listings/o-trip',
    )

    const listingUrl = callsTo(fetchMock, '/listings')[0]
    expect(listingUrl.searchParams.get('organizer')).toBe('me')
    expect(listingUrl.searchParams.get('pageSize')).toBe('100')
    const requestUrl = callsTo(fetchMock, '/users/me/join-requests')[0]
    // upcomingOnly=true başlamış etkinlikleri dışarıda bırakır; geçmiş için false istenir.
    expect(requestUrl.searchParams.get('upcomingOnly')).toBe('false')
    expect(requestUrl.searchParams.getAll('status')).toEqual(['pending', 'approved', 'waitlisted', 'offered'])
  })

  it('menüden kalkan My requests ve My listings sayfalarına bağlantı verir (PO kararı)', async () => {
    const user = userEvent.setup()
    await open(
      () => pageOf([]),
      () => pageOf([]),
    )
    const related = screen.getByRole('list', { name: 'Related pages' })
    expect(within(related).getByRole('link', { name: 'My listings' })).toHaveAttribute('href', '/my-listings')

    // Teklif yanıtlama ve istek geri çekme My requests'te kalır.
    await user.click(within(related).getByRole('link', { name: 'My requests' }))
    expect(await screen.findByRole('heading', { name: 'My requests' })).toBeInTheDocument()
  })

  it('başlamış etkinlik yaklaşanlarda kalır', async () => {
    await open(
      () => pageOf([mine('l-now', 'Morning run', '2026-12-23T08:00:00+03:00', 'started')]),
      () =>
        pageOf([
          request('r-now', 'o-now', 'Sunset walk', '2026-12-23T16:00:00+03:00', 'started', {
            status: 'approved',
          }),
        ]),
    )

    await screen.findByRole('article', { name: 'Morning run' })
    expect(titlesIn('Upcoming')).toEqual(['Morning run', 'Sunset walk'])
    expect(within(screen.getByRole('article', { name: 'Sunset walk' })).getByText(/Started/)).toBeInTheDocument()
  })

  it('All / Joined / Organized filtreleri listeyi süzer ve adreste kalır', async () => {
    const user = userEvent.setup()
    const { fetchMock, router } = await open(
      () => pageOf(MIXED.listings),
      () => pageOf(MIXED.requests),
    )
    await screen.findByRole('article', { name: 'Football match' })
    const requestsBefore = fetchMock.mock.calls.length

    await user.click(screen.getByRole('button', { name: 'Joined' }))
    expect(screen.getByRole('button', { name: 'Joined' })).toHaveAttribute('aria-pressed', 'true')
    expect(router.state.location.search).toBe('?filter=joined')
    expect(titlesIn('Upcoming')).toEqual(['Belgrad Forest walk', 'Board games', 'Bouldering', 'Jazz concert'])
    expect(titlesIn('Past')).toEqual(['Bursa trip'])
    expect(titlesIn('Cancelled')).toEqual(['Coastal ride'])

    await user.click(screen.getByRole('button', { name: 'Organized' }))
    expect(router.state.location.search).toBe('?filter=organized')
    expect(titlesIn('Upcoming')).toEqual(['Night ride', 'Football match'])
    expect(titlesIn('Past')).toEqual(['Chess night'])
    expect(screen.queryByRole('region', { name: 'Cancelled' })).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'All' }))
    expect(router.state.location.search).toBe('')
    expect(titlesIn('Upcoming')).toHaveLength(6)

    // Filtre istemcide uygulanır, yeni istek atılmaz.
    expect(fetchMock.mock.calls.length).toBe(requestsBefore)
  })

  it('adresteki filtreyle açılır; filtrede öğe yoksa o filtreye özgü boş mesaj gösterir', async () => {
    await open(
      () => pageOf([mine('l-football', 'Football match', '2027-01-20T18:00:00+03:00')]),
      () => pageOf([]),
      '/my-activities?filter=joined',
    )

    expect(
      await screen.findByText('You have not joined or requested to join any upcoming activities.'),
    ).toBeInTheDocument()
    expect(screen.getByText('No past activities you joined.')).toBeInTheDocument()
    expect(screen.queryByText('Football match')).not.toBeInTheDocument()
  })

  it('çok sayfalı yanıtların tüm sayfalarını çeker', async () => {
    const firstListings = Array.from({ length: 100 }, (_, i) =>
      mine(`l-${i}`, `Listing ${i}`, `2027-03-01T10:00:00+03:00`, 'completed'),
    )
    const { fetchMock } = await open(
      (url) =>
        url.searchParams.get('page') === '1'
          ? pageOf(firstListings, 101, 1)
          : pageOf([mine('l-last', 'Last listing', '2027-01-05T10:00:00+03:00')], 101, 2),
      (url) =>
        url.searchParams.get('page') === '1'
          ? pageOf(
              Array.from({ length: 100 }, (_, i) =>
                request(`r-${i}`, `o-${i}`, `Joined ${i}`, '2026-11-01T10:00:00+03:00', 'completed', {
                  status: 'approved',
                }),
              ),
              101,
              1,
            )
          : pageOf(
              [request('r-last', 'o-last', 'Last joined', '2027-01-06T10:00:00+03:00', 'open')],
              101,
              2,
            ),
    )

    expect(await screen.findByRole('article', { name: 'Last listing' })).toBeInTheDocument()
    expect(screen.getByRole('article', { name: 'Last joined' })).toBeInTheDocument()
    expect(callsTo(fetchMock, '/listings').map((url) => url.searchParams.get('page'))).toEqual(['1', '2'])
    expect(callsTo(fetchMock, '/users/me/join-requests').map((url) => url.searchParams.get('page'))).toEqual([
      '1',
      '2',
    ])
    expect(titlesIn('Past')).toHaveLength(200)
  })

  it('aynı ilan iki kez çıkmaz: organizatörlük önce gelir, istekler arasında en ileri durum kalır', async () => {
    await open(
      () => pageOf([mine('l-football', 'Football match', '2027-01-20T18:00:00+03:00')]),
      () =>
        pageOf([
          request('r-1', 'l-football', 'Football match', '2027-01-20T18:00:00+03:00', 'open', {
            status: 'approved',
          }),
          request('r-2', 'o-hike', 'Belgrad Forest walk', '2027-01-10T09:00:00+03:00', 'open'),
          request('r-3', 'o-hike', 'Belgrad Forest walk', '2027-01-10T09:00:00+03:00', 'open', {
            status: 'approved',
          }),
        ]),
    )

    await screen.findByRole('article', { name: 'Football match' })
    expect(titlesIn('Upcoming')).toEqual(['Belgrad Forest walk', 'Football match'])
    const football = screen.getByRole('article', { name: 'Football match' })
    expect(within(football).getByText('You organize')).toBeInTheDocument()
    expect(within(football).queryByText('Approved')).not.toBeInTheDocument()
    expect(
      within(screen.getByRole('article', { name: 'Belgrad Forest walk' })).getByText('Approved'),
    ).toBeInTheDocument()
  })

  it('hiç etkinlik yoksa boş durumları ve bağlantıları gösterir', async () => {
    await open(
      () => pageOf([]),
      () => pageOf([]),
    )

    expect(
      await screen.findByText(
        'No upcoming activities. Activities you organize, join or request to join will appear here.',
      ),
    ).toBeInTheDocument()
    expect(screen.getByText('No past activities yet.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Find an activity' })).toHaveAttribute('href', '/')
    expect(screen.getByRole('link', { name: 'create a listing' })).toHaveAttribute('href', '/listings/new')
  })

  it('ileri tarihli iptal edilen etkinlik Past değil Cancelled altında görünür', async () => {
    await open(
      () => pageOf([mine('l-future-cancel', 'Winter hike', '2027-01-23T09:00:00+03:00', 'cancelled')]),
      () => pageOf([]),
    )

    await screen.findByRole('article', { name: 'Winter hike' })
    expect(titlesIn('Upcoming')).toEqual([])
    expect(titlesIn('Past')).toEqual([])
    expect(titlesIn('Cancelled')).toEqual(['Winter hike'])
  })

  it('hata olursa mesajı gösterir; "Try again" yeniden yükler', async () => {
    const user = userEvent.setup()
    let calls = 0
    await open(
      () => pageOf([mine('l-football', 'Football match', '2027-01-20T18:00:00+03:00')]),
      () => (calls++ === 0 ? problem(503, 'SERVICE_UNAVAILABLE', 'Try again later.') : pageOf([])),
    )

    expect(await screen.findByText('Try again later.')).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Upcoming' })).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('article', { name: 'Football match' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Try again' })).not.toBeInTheDocument()
  })
})
