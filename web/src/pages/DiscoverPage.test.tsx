import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { CurrentUser } from '@/lib/auth-api'
import type { ListingSummary, Recommendations } from '@/lib/discover'
import { API_PREFIX, API_URL } from '@/lib/env'
import { CATEGORIES, CHESS, HIKING, othersListing } from '@/test/listings'
import { jsonResponse, problem, renderApp, startSignedIn, USER } from '@/test/utils'

// Kabul senaryoları: tests/features/t08_discovery.feature (US-16, US-17, US-35) ve
// t06_activity_listings.feature (US-12-S3, US-12-S4).

// Leaflet jsdom'da çizilmez (#105'teki LocationPicker testleri gibi): harita, alanları düğme
// olarak gösteren ve "haritaya tıklama"yı taklit eden bir sahteyle değiştirilir.
vi.mock('@/components/discover/DiscoverMap', () => ({
  default: ({
    listings,
    point,
    onPick,
    onSelect,
  }: {
    listings: ListingSummary[]
    point: { lat: number; lng: number } | null
    onPick: (point: { lat: number; lng: number }) => void
    onSelect: (id: string) => void
  }) => (
    <div role="group" aria-label="Activities map" data-center={point ? `${point.lat},${point.lng}` : 'none'}>
      {listings.map((listing) => (
        <button
          key={listing.id}
          type="button"
          aria-label={`Area: ${listing.title}`}
          data-position={`${listing.publicArea.center.lat},${listing.publicArea.center.lng}`}
          onClick={() => onSelect(listing.id)}
        />
      ))}
      <button type="button" onClick={() => onPick({ lat: 41.05, lng: 29.01 })}>
        Pick a point on the map
      </button>
    </div>
  ),
}))

function summary(overrides: Partial<ListingSummary>): ListingSummary {
  // Özet: tam nokta (exactLocation) ve viewer yok (FR-13).
  const { exactLocation: _exact, viewer: _viewer, description: _description, ...rest } = othersListing()
  void _exact
  void _viewer
  void _description
  return { ...rest, ...overrides } as ListingSummary
}

const FOREST = summary({ id: 'l-forest', title: 'Belgrad Forest walk' })
const FULL = summary({
  id: 'l-full',
  title: 'Laser tag night',
  category: { id: CHESS, name: 'Chess' },
  startTime: '2027-01-11T19:00:00+03:00',
  placesLeft: 0,
  waitlistOnly: true,
  status: 'full',
  difficulty: 'advanced',
  cost: { type: 'estimated', amountPerPerson: 150, currency: 'TRY' },
  publicArea: { district: 'Kadıköy', city: 'İstanbul', center: { lat: 40.99, lng: 29.03 } },
})

type Reply = (query: URLSearchParams) => Response

/** Sahte backend: `/listings` sorgularını kaydeder, yanıtı `reply` verir. */
function fakeApi(reply: Reply = () => page([FOREST, FULL])) {
  const queries: URLSearchParams[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const url = new URL(String(input).replace(API_URL, 'http://api'))
      const path = url.pathname.replace(API_PREFIX, '')
      if (path === '/categories') return jsonResponse(CATEGORIES)
      if (path === '/listings') {
        queries.push(url.searchParams)
        return reply(url.searchParams)
      }
      throw new Error(`Beklenmeyen istek: ${path}`)
    }),
  )
  return queries
}

function page(items: ListingSummary[], totalItems = items.length) {
  return jsonResponse({ page: 1, pageSize: 20, totalItems, items })
}

/** Son `/listings` sorgusu, sıralı ve okunur: "category=…&page=1&pageSize=20". */
function last(queries: URLSearchParams[]): Record<string, string | string[]> {
  const query = queries.at(-1)!
  const out: Record<string, string | string[]> = {}
  for (const key of new Set(query.keys())) {
    const values = query.getAll(key)
    out[key] = values.length > 1 ? values : values[0]!
  }
  return out
}

async function openDiscover(path = '/discover') {
  const router = renderApp(path)
  await screen.findByRole('heading', { name: 'Find your next activity' })
  return router
}

const activities = () => screen.findByRole('list', { name: 'Activities' })
const filtersButton = () => screen.getByRole('button', { name: /^Filters/ })
/** Search dışındaki filtreler "Filters" düğmesinin açtığı paneldedir. */
const openFilters = () => userEvent.click(filtersButton())
const card = (title: string) => screen.getByRole('article', { name: title })

function stubGeolocation(result: { lat: number; lng: number } | 'denied') {
  // Tarayıcıdaki gibi sonuç her zaman sonradan (ayrı bir görevde) gelir.
  const getCurrentPosition = vi.fn((ok: PositionCallback, fail?: PositionErrorCallback | null) => {
    setTimeout(() => {
      if (result === 'denied') fail?.({ code: 1, message: 'User denied' } as GeolocationPositionError)
      else ok({ coords: { latitude: result.lat, longitude: result.lng } } as GeolocationPosition)
    }, 0)
  })
  Object.defineProperty(navigator, 'geolocation', { configurable: true, value: { getCurrentPosition } })
  return getCurrentPosition
}

afterEach(() => {
  Reflect.deleteProperty(navigator, 'geolocation')
})

describe('US-16: keşif listesi', () => {
  it('US-16-S1: filtresiz açılır; açık ve dolu ilanlar başlangıca göre, dolu olan "Waitlist" ile', async () => {
    const queries = fakeApi()
    await openDiscover()

    const list = await activities()
    expect(within(list).getAllByRole('article').map((item) => item.getAttribute('aria-label'))).toEqual([
      'Belgrad Forest walk',
      'Laser tag night',
    ])
    expect(within(card('Laser tag night')).getByText('Waitlist')).toBeInTheDocument()
    expect(within(card('Belgrad Forest walk')).getByText('5 places left')).toBeInTheDocument()
    // İptal edilen ve başlamış ilanları backend süzer; istek yalnızca sayfayı içerir.
    expect(last(queries)).toEqual({ page: '1', pageSize: '20' })
    expect(screen.getByText('2 activities · sorted by start time')).toBeInTheDocument()
  })

  it('Search dışındaki filtreler, arama kutusunun yanındaki "Filters" düğmesinin altında toplanır', async () => {
    fakeApi()
    await openDiscover()
    await activities()

    const search = screen.getByRole('search', { name: 'Filter activities' })
    const button = within(search).getByRole('button', { name: 'Filters' })
    // Düğme, Search düğmesiyle aynı satırda, hemen ardından gelir.
    expect(within(search).getByRole('button', { name: 'Search' }).nextElementSibling).toBe(button)
    expect(button).toHaveAttribute('aria-expanded', 'false')
    for (const label of ['From', 'To', 'Difficulty', 'Distance', 'Max cost (₺)']) {
      expect(screen.getByLabelText(label)).not.toBeVisible()
    }
    expect(screen.queryByRole('checkbox', { name: 'Free only' })).not.toBeInTheDocument()

    await userEvent.click(button)
    expect(button).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByLabelText('Difficulty')).toBeVisible()
    expect(await screen.findByRole('checkbox', { name: 'Hiking' })).toBeVisible()

    // Seçilen filtre sayısı düğmede görünür.
    await userEvent.click(screen.getByRole('checkbox', { name: 'Free only' }))
    await waitFor(() => expect(filtersButton()).toHaveAccessibleName('Filters (1 active)'))
    await userEvent.click(screen.getByRole('checkbox', { name: 'Free only' }))
    await waitFor(() => expect(filtersButton()).toHaveAccessibleName('Filters'))

    // Ücret metin kutusu URL'ye yazılınca form yeniden kurulur; panel yine açık kalır.
    await userEvent.type(screen.getByLabelText('Max cost (₺)'), '50')
    await userEvent.click(screen.getByRole('searchbox', { name: 'Search' }))
    await waitFor(() => expect(filtersButton()).toHaveAccessibleName('Filters (1 active)'))
    expect(screen.getByLabelText('Max cost (₺)')).toBeVisible()

    await userEvent.click(filtersButton())
    expect(screen.getByLabelText('Difficulty')).not.toBeVisible()
  })

  it('etkin filtreler arama satırının altında etiket olarak görünür; ✕ ve "Clear all" ile kaldırılır', async () => {
    const queries = fakeApi()
    const router = await openDiscover(
      `/discover?q=hike&category=${HIKING}&from=2026-12-10&to=2026-12-12&difficulty=beginner` +
        '&maxCost=100&lat=41.01&lng=29.02&radiusKm=10',
    )
    await activities()

    // Panel kapalıyken de neyin uygulandığı görünür; Search metni etiket olmaz (kutuda görünüyor).
    expect(filtersButton()).toHaveAttribute('aria-expanded', 'false')
    const chips = screen.getByRole('list', { name: 'Active filters' })
    await waitFor(() =>
      expect(within(chips).getAllByRole('listitem').map((item) => item.textContent)).toEqual([
        'Hiking',
        'From 10 Dec 2026',
        'Until 12 Dec 2026',
        'Beginner',
        'Within 10 km',
        'Up to ₺100',
        'Clear all',
      ]),
    )

    await userEvent.click(within(chips).getByRole('button', { name: 'Remove filter: Beginner' }))
    await waitFor(() => expect(router.state.location.search).not.toContain('difficulty'))
    expect(last(queries)).not.toHaveProperty('difficulty')
    expect(last(queries)).toMatchObject({ q: 'hike', category: HIKING, radiusKm: '10' })

    await userEvent.click(screen.getByRole('button', { name: 'Remove filter: Up to ₺100' }))
    await waitFor(() => expect(router.state.location.search).not.toContain('maxCost'))

    await userEvent.click(screen.getByRole('button', { name: 'Clear all' }))
    // Search metni ve seçilen nokta kalır; diğer filtreler kalkar ve etiketler kaybolur.
    await waitFor(() => expect(router.state.location.search).toBe('?q=hike&lat=41.01&lng=29.02'))
    expect(screen.queryByRole('list', { name: 'Active filters' })).not.toBeInTheDocument()
    expect(screen.getByRole('searchbox', { name: 'Search' })).toHaveValue('hike')
    expect(filtersButton()).toHaveAccessibleName('Filters')
  })

  it('tek etkin filtrede yalnızca etiketi görünür ("Clear all" yok)', async () => {
    fakeApi()
    await openDiscover('/discover?freeOnly=true')
    await activities()

    const chips = screen.getByRole('list', { name: 'Active filters' })
    expect(within(chips).getByText('Free only')).toBeInTheDocument()
    expect(within(chips).queryByRole('button', { name: 'Clear all' })).not.toBeInTheDocument()
  })

  it('kart: başlık bağlantısı, kategori, zaman, ilçe, ücret, organizatör, güven puanı ve rozetler', async () => {
    fakeApi(() =>
      page([
        summary({
          ...FULL,
          distanceKm: 3,
          club: { id: 'club', name: 'ITU Outdoor Club', logoUrl: null },
          audience: 'club_members',
          organizer: {
            ...FOREST.organizer,
            verifiedStudent: { universityId: 'itu', universityName: 'ITU' },
          },
        }),
      ]),
    )
    await openDiscover('/discover?lat=41&lng=29')

    await activities()
    const item = card('Laser tag night')
    expect(within(item).getByRole('link', { name: 'Laser tag night' })).toHaveAttribute('href', '/listings/l-full')
    expect(item).toHaveTextContent('Mon 11 Jan, 19:00 · Kadıköy · 3 km away')
    expect(item).toHaveTextContent('Chess · Advanced · ₺150 est.')
    // Kartta rozetler adın yanında yalnızca simgedir; metinleri ekran okuyucu için durur.
    expect(item).toHaveTextContent('by Grace HopperVerified student · ITUOften cancels· 4.6 / 5')
    expect(within(item).getByText('Verified student · ITU')).toHaveClass('sr-only')
    expect(within(item).getByText('Often cancels')).toHaveClass('sr-only')
    for (const badge of ['Verified student · ITU', 'Often cancels', 'ITU Outdoor Club', 'Club members only']) {
      expect(within(item).getByText(badge)).toBeInTheDocument()
    }
  })

  it('US-16-S2: kategori, zorluk ve "free" birlikte uygulanır ve URL’ye yazılır', async () => {
    const queries = fakeApi()
    const router = await openDiscover()
    await activities()

    await openFilters()
    await userEvent.click(await screen.findByRole('checkbox', { name: 'Hiking' }))
    await userEvent.selectOptions(screen.getByLabelText('Difficulty'), 'beginner')
    await userEvent.click(screen.getByRole('checkbox', { name: 'Free only' }))

    await waitFor(() =>
      expect(last(queries)).toEqual({
        category: HIKING,
        difficulty: 'beginner',
        freeOnly: 'true',
        page: '1',
        pageSize: '20',
      }),
    )
    expect(router.state.location.search).toBe(`?category=${HIKING}&difficulty=beginner&freeOnly=true`)
  })

  it('URL’deki filtreler ilk isteğe yansır ve formda görünür (sayfa yenilenince korunur)', async () => {
    const queries = fakeApi()
    await openDiscover(
      `/discover?q=laser+tag&category=${HIKING}&category=${CHESS}&from=2026-12-10&to=2026-12-12` +
        '&difficulty=advanced&maxCost=100&lat=41.01&lng=29.02&radiusKm=10&page=2',
    )

    await waitFor(() =>
      expect(last(queries)).toEqual({
        q: 'laser tag',
        category: [HIKING, CHESS],
        from: '2026-12-10T00:00:00+03:00',
        to: '2026-12-12T23:59:59+03:00',
        difficulty: 'advanced',
        maxCost: '100',
        lat: '41.01',
        lng: '29.02',
        radiusKm: '10',
        page: '2',
        pageSize: '20',
      }),
    )
    expect(screen.getByRole('searchbox', { name: 'Search' })).toHaveValue('laser tag')
    // q dışında 7 etkin filtre: 2 kategori, from, to, zorluk, ücret, mesafe.
    expect(filtersButton()).toHaveAccessibleName('Filters (7 active)')
    await openFilters()
    expect(await screen.findByRole('checkbox', { name: 'Chess' })).toBeChecked()
    expect(screen.getByLabelText('From')).toHaveValue('2026-12-10')
    expect(screen.getByLabelText('Distance')).toHaveValue('10')
    expect(screen.getByLabelText('Max cost (₺)')).toHaveValue(100)
  })

  it('US-16-S3: konum seçiliyken 10 km sınırı istenir; konum yokken mesafe kapalıdır', async () => {
    const queries = fakeApi()
    const router = await openDiscover()
    await activities()
    await openFilters()
    expect(screen.getByLabelText('Distance')).toBeDisabled()
    expect(screen.getByText(/Choose your location first/)).toBeInTheDocument()

    router.navigate('/discover?lat=41.01&lng=29.02')
    await waitFor(() => expect(screen.getByLabelText('Distance')).toBeEnabled())
    await userEvent.selectOptions(screen.getByLabelText('Distance'), '10')

    await waitFor(() => expect(last(queries)).toMatchObject({ lat: '41.01', lng: '29.02', radiusKm: '10' }))
    expect(screen.getByText('Measured from the centre of each district.')).toBeInTheDocument()
  })

  it('filtre panelindeki "Use my location", mesafe filtresini açar', async () => {
    stubGeolocation({ lat: 41.04321, lng: 29.00987 })
    const queries = fakeApi()
    await openDiscover()
    await activities()
    await openFilters()

    const panel = screen.getByRole('region', { name: 'Filter options' })
    expect(within(panel).getByLabelText('Distance')).toBeDisabled()
    await userEvent.click(within(panel).getByRole('button', { name: 'Use my location' }))

    await waitFor(() => expect(within(panel).getByLabelText('Distance')).toBeEnabled())
    expect(last(queries)).toMatchObject({ lat: '41.04321', lng: '29.00987' })
    // Konum alındıktan sonra paneldeki düğme kalkar; panel açık kalır.
    expect(within(panel).queryByRole('button', { name: 'Use my location' })).not.toBeInTheDocument()
    expect(within(panel).getByText('Measured from the centre of each district.')).toBeVisible()

    await userEvent.selectOptions(within(panel).getByLabelText('Distance'), '10')
    await waitFor(() => expect(last(queries)).toMatchObject({ lat: '41.04321', lng: '29.00987', radiusKm: '10' }))
  })

  it('US-16-S4: sonuç yoksa "No activities found" ve filtreleri temizleme seçeneği', async () => {
    const queries = fakeApi((query) => (query.has('difficulty') ? page([]) : page([FOREST])))
    const router = await openDiscover('/discover?difficulty=advanced&freeOnly=true')

    expect(await screen.findByText('No activities found')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Clear filters' }))

    expect(await activities()).toBeInTheDocument()
    expect(router.state.location.search).toBe('')
    expect(last(queries)).toEqual({ page: '1', pageSize: '20' })
  })

  it('sayfalar arasında gezinir; sayfa URL’ye yazılır', async () => {
    const queries = fakeApi(() => page([FOREST], 25))
    const router = await openDiscover()

    expect(await screen.findByText('Page 1 of 2')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Next' }))

    await waitFor(() => expect(last(queries)).toEqual({ page: '2', pageSize: '20' }))
    expect(router.state.location.search).toBe('?page=2')
  })

  it('422 alan hatasını ilgili filtrenin altında gösterir', async () => {
    fakeApi(() =>
      problem(422, 'VALIDATION_FAILED', 'Some fields are invalid. Correct them and try again.', [
        { field: 'maxCost', code: 'greater_than_equal', message: 'Input should be greater than or equal to 0' },
      ]),
    )
    await openDiscover('/discover?maxCost=-5')

    expect(await screen.findByRole('alert')).toHaveTextContent('Some fields are invalid.')
    expect(screen.getByText('Input should be greater than or equal to 0')).toBeInTheDocument()
    // Hatalı alan paneldeyse panel kendiliğinden açılır.
    expect(filtersButton()).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByLabelText('Max cost (₺)')).toBeVisible()
    expect(screen.getByLabelText('Max cost (₺)')).toHaveAttribute('aria-invalid', 'true')
  })

  it('sunucu hatasında mesajı gösterir', async () => {
    fakeApi(() => problem(503, 'SERVICE_UNAVAILABLE', 'Search is not available right now.'))
    await openDiscover()

    expect(await screen.findByRole('alert')).toHaveTextContent('Search is not available right now.')
  })

  it('Max cost yazıp hemen kategoriye tıklayınca iki filtre de korunur (300 ve -50)', async () => {
    const queries = fakeApi()
    const router = await openDiscover()
    await activities()
    await openFilters()

    const maxCost = screen.getByLabelText('Max cost (₺)')
    const chess = await screen.findByRole('checkbox', { name: 'Chess' })
    await userEvent.type(maxCost, '300')
    await userEvent.click(chess)

    await waitFor(() =>
      expect(last(queries)).toEqual({
        category: CHESS,
        maxCost: '300',
        page: '1',
        pageSize: '20',
      }),
    )
    expect(router.state.location.search).toBe(`?category=${CHESS}&maxCost=300`)
    expect(chess).toBeChecked()
    expect(maxCost).toHaveValue(300)

    const hiking = screen.getByRole('checkbox', { name: 'Hiking' })
    await userEvent.clear(maxCost)
    await userEvent.type(maxCost, '-50')
    await userEvent.click(hiking)

    await waitFor(() =>
      expect(router.state.location.search).toBe(`?category=${CHESS}&category=${HIKING}&maxCost=-50`),
    )
    expect(hiking).toBeChecked()
    expect(maxCost).toHaveValue(-50)
    // Etiketler panelin altında; panel yerinde ve açık kalır.
    const panel = screen.getByRole('region', { name: 'Filter options' })
    expect(panel).toBeVisible()
    expect(panel.compareDocumentPosition(screen.getByRole('list', { name: 'Active filters' }))).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    )
  })

  it('ters tarih aralığında (From > To) uyarı gösterir ve "No activities found" göstermez', async () => {
    const queries = fakeApi()
    await openDiscover()
    await activities()
    await openFilters()
    const callsBefore = queries.length

    fireEvent.change(screen.getByLabelText('From'), { target: { value: '2027-01-10' } })
    fireEvent.change(screen.getByLabelText('To'), { target: { value: '2026-12-25' } })

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'End date must be on or after the start date.',
    )
    expect(screen.getByLabelText('To')).toHaveAttribute('aria-invalid', 'true')
    expect(screen.queryByText('No activities found')).not.toBeInTheDocument()
    // Geçerli aralık verilmeden fazladan ters sorgu gitmez (From tek başına 1 kez sorulur).
    expect(queries.length).toBe(callsBefore + 1)

    // Aynı günün seçilmesi geçerli kalır ve istek gönderir.
    fireEvent.change(screen.getByLabelText('To'), { target: { value: '2027-01-10' } })
    await waitFor(() =>
      expect(last(queries)).toMatchObject({
        from: '2027-01-10T00:00:00+03:00',
        to: '2027-01-10T23:59:59+03:00',
      }),
    )
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('Max cost yazıp hemen zorluk veya tarih seçince iki filtre de korunur', async () => {
    const queries = fakeApi()
    const router = await openDiscover()
    await activities()
    await openFilters()

    const maxCost = screen.getByLabelText('Max cost (₺)')
    await userEvent.type(maxCost, '250')
    await userEvent.selectOptions(screen.getByLabelText('Difficulty'), 'intermediate')

    await waitFor(() =>
      expect(last(queries)).toMatchObject({
        difficulty: 'intermediate',
        maxCost: '250',
      }),
    )
    expect(router.state.location.search).toBe('?difficulty=intermediate&maxCost=250')
  })
})

describe('US-35: anahtar kelimeyle arama', () => {
  it('US-35-S1: "laser tag" araması isteğe ve URL’ye yazılır', async () => {
    const queries = fakeApi()
    const router = await openDiscover()
    await activities()

    await userEvent.type(screen.getByRole('searchbox', { name: 'Search' }), '  laser tag ')
    await userEvent.click(screen.getByRole('button', { name: 'Search' }))

    await waitFor(() => expect(last(queries)).toEqual({ q: 'laser tag', page: '1', pageSize: '20' }))
    expect(router.state.location.search).toBe('?q=laser+tag')
  })

  it('US-35-S2: "free" filtresiyle birlikte aranır', async () => {
    const queries = fakeApi()
    await openDiscover('/discover?freeOnly=true')
    await activities()

    await userEvent.type(screen.getByRole('searchbox', { name: 'Search' }), 'laser tag{Enter}')

    await waitFor(() => expect(last(queries)).toMatchObject({ q: 'laser tag', freeOnly: 'true' }))
  })
})

describe('US-17: harita', () => {
  it('US-17-S1: konum izni verilirse harita konuma ortalanır ve çevredeki ilanlar görünür', async () => {
    const getPosition = stubGeolocation({ lat: 41.04321, lng: 29.00987 })
    const queries = fakeApi()
    const router = await openDiscover()
    await activities()

    await userEvent.click(screen.getByRole('button', { name: 'Map' }))

    expect(getPosition).toHaveBeenCalledTimes(1)
    const map = await screen.findByRole('group', { name: 'Activities map' })
    await waitFor(() => expect(map).toHaveAttribute('data-center', '41.04321,29.00987'))
    await waitFor(() =>
      expect(last(queries)).toEqual({ lat: '41.04321', lng: '29.00987', page: '1', pageSize: '100' }),
    )
    expect(await within(map).findByRole('button', { name: 'Area: Belgrad Forest walk' })).toBeInTheDocument()
      expect(router.state.location.search).toBe('?view=map')
    expect(screen.getByText('Centre: 41.043, 29.010')).toBeInTheDocument()
      await openFilters()
      await userEvent.selectOptions(screen.getByLabelText('Distance'), '10')
      await waitFor(() =>
        expect(last(queries)).toMatchObject({ lat: '41.04321', lng: '29.00987', radiusKm: '10' }),
      )
      expect(router.state.location.search).toBe('?radiusKm=10&view=map')
  })

  it('US-17-S2: konum izni yoksa haritadan nokta seçtirilir; o noktanın çevresi gösterilir', async () => {
    stubGeolocation('denied')
    const queries = fakeApi()
    await openDiscover()
    await activities()

    await userEvent.click(screen.getByRole('button', { name: 'Map' }))

    expect(await screen.findByText(/Location not allowed\. Click on the map to choose a point/)).toBeInTheDocument()
    expect(screen.getByText('Choose a point on the map to see activities around it.')).toBeInTheDocument()
    await openFilters()
    expect(screen.getByLabelText('Distance')).toBeDisabled()

    await userEvent.click(screen.getByRole('button', { name: 'Pick a point on the map' }))

    await waitFor(() => expect(last(queries)).toMatchObject({ lat: '41.05', lng: '29.01', pageSize: '100' }))
    expect(screen.getByLabelText('Distance')).toBeEnabled()
    expect(screen.queryByText('Choose a point on the map to see activities around it.')).not.toBeInTheDocument()
  })

  it('tarayıcı konum desteklemiyorsa izin reddi gibi davranır', async () => {
    fakeApi()
    await openDiscover()
    await activities()

    await userEvent.click(screen.getByRole('button', { name: 'Use my location' }))

    expect(await screen.findByText(/Location not allowed/)).toBeInTheDocument()
  })

  it('US-17-S3: alana tıklayınca kısa özet ve ayrıntı bağlantısı görünür', async () => {
    fakeApi()
    await openDiscover('/discover?view=map&lat=41&lng=29')

    const map = await screen.findByRole('group', { name: 'Activities map' })
    await userEvent.click(await within(map).findByRole('button', { name: 'Area: Laser tag night' }))

    const aside = screen.getByRole('complementary', { name: 'Selected activity' })
    expect(within(aside).getByRole('article', { name: 'Laser tag night' })).toHaveTextContent('Waitlist')
    expect(within(aside).getByRole('link', { name: 'View details' })).toHaveAttribute('href', '/listings/l-full')
  })

  it('US-12-S3/S4: haritada yalnızca ilçe merkezi kullanılır; tam nokta yanıtta da yok', async () => {
    fakeApi()
    await openDiscover('/discover?view=map&lat=41&lng=29')

    const area = await screen.findByRole('button', { name: 'Area: Laser tag night' })
    expect(area).toHaveAttribute('data-position', '40.99,29.03')
    expect(FULL).not.toHaveProperty('exactLocation')
    expect(screen.getByText(/never at the meeting point/)).toBeInTheDocument()
  })

  it('100’den fazla sonuç varsa haritada ilk 100’ün gösterildiğini söyler', async () => {
    fakeApi(() => page([FOREST], 140))
    await openDiscover('/discover?view=map&lat=41&lng=29')

    expect(await screen.findByText(/Showing the first 100 activities\./)).toBeInTheDocument()
  })
})

describe('navbar', () => {
  it('"Discover" bağlantısı keşif sayfasını açar', async () => {
    startSignedIn()
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = new URL(String(input).replace(API_URL, 'http://api'))
        const path = url.pathname.replace(API_PREFIX, '')
        if (path === '/users/me') return jsonResponse(USER)
        if (path === '/notifications') return jsonResponse({ page: 1, pageSize: 1, totalItems: 0, unreadCount: 0, items: [] })
        if (path === '/categories') return jsonResponse(CATEGORIES)
        if (path === '/listings') return page([FOREST, FULL])
        if (path === '/recommendations') return jsonResponse({ basis: 'interests', items: [] })
        throw new Error(`Beklenmeyen istek: ${path}`)
      }),
    )
    renderApp('/')

    await userEvent.click(await screen.findByRole('link', { name: 'Discover' }))

    expect(await screen.findByRole('heading', { name: 'Find your next activity' })).toBeInTheDocument()
  })
})

describe('US-26: önerilen etkinlikler', () => {
  const withInterests = {
    ...USER,
    interests: [{ categoryId: HIKING, categoryName: 'Hiking', experienceLevel: 'beginner' as const }],
  }

  function stubSignedInApi(
    user: CurrentUser = withInterests,
    recommendations: Response | (() => Response) = () =>
      jsonResponse({ basis: 'interests_and_history', items: [FOREST] } satisfies Recommendations),
  ) {
    let recCalls = 0
    startSignedIn()
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = new URL(String(input).replace(API_URL, 'http://api'))
        const path = url.pathname.replace(API_PREFIX, '')
        if (path === '/users/me') return jsonResponse(user)
        if (path === '/notifications') return jsonResponse({ page: 1, pageSize: 1, totalItems: 0, unreadCount: 0, items: [] })
        if (path === '/categories') return jsonResponse(CATEGORIES)
        if (path === '/listings') return page([FOREST, FULL])
        if (path === '/recommendations') {
          recCalls += 1
          return typeof recommendations === 'function' ? recommendations() : recommendations.clone()
        }
        throw new Error(`Beklenmeyen istek: ${path}`)
      }),
    )
    return () => recCalls
  }

  it('oturumsuz ziyaretçiye öneri bölümü gösterilmez ve /recommendations çağrılmaz', async () => {
    fakeApi()
    await openDiscover()
    await activities()
    expect(screen.queryByRole('heading', { name: 'Recommended for you' })).not.toBeInTheDocument()
  })

  it('US-26-S1: geçmişi olan oturumlu kullanıcıya önerileri ve gerekçesini gösterir', async () => {
    stubSignedInApi()
    await openDiscover()

    const list = await screen.findByRole('list', { name: 'Recommended activities' })
    expect(screen.getByText('Based on your interests and past activities')).toBeInTheDocument()
    expect(within(list).getByRole('link', { name: 'Belgrad Forest walk' })).toHaveAttribute('href', '/listings/l-forest')
  })

  it('US-26-S2: katılımı olmayan yeni kullanıcıya ilgi alanına dayalı öneri gösterir', async () => {
    stubSignedInApi(withInterests, () =>
      jsonResponse({ basis: 'interests', items: [FOREST] } satisfies Recommendations),
    )
    await openDiscover()

    expect(await screen.findByText('Based on your interests')).toBeInTheDocument()
    expect(await screen.findByRole('list', { name: 'Recommended activities' })).toBeInTheDocument()
  })

  it('UC-16 E1: ilgi alanı olmayan kullanıcıda boş öneride profil düzenleme bağlantısı sunar', async () => {
    stubSignedInApi(USER, () => jsonResponse({ basis: 'interests', items: [] } satisfies Recommendations))
    await openDiscover()

    expect(await screen.findByText(/Add interests to your profile/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Add interests' })).toHaveAttribute('href', '/profile/edit')
  })

  it('UC-16 E2: ilgi alanı olup uygun öneri yoksa boş durum mesajı gösterir', async () => {
    stubSignedInApi(withInterests, () => jsonResponse({ basis: 'interests', items: [] } satisfies Recommendations))
    await openDiscover()

    expect(await screen.findByText(/No recommended activities right now/)).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Add interests' })).not.toBeInTheDocument()
  })

  it('filtre uygulandığında öneri bölümü gizlenir, temizlenince geri döner', async () => {
    const recCalls = stubSignedInApi()
    await openDiscover()
    await screen.findByRole('list', { name: 'Recommended activities' })
    expect(recCalls()).toBe(1)

    await openFilters()
    await userEvent.click(screen.getByRole('checkbox', { name: 'Free only' }))
    expect(screen.queryByRole('heading', { name: 'Recommended for you' })).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('checkbox', { name: 'Free only' }))
    expect(await screen.findByRole('list', { name: 'Recommended activities' })).toBeInTheDocument()
  })

  it('NFR-11: öneri servisi hata verirse keşif listesi çalışmaya devam eder', async () => {
    stubSignedInApi(withInterests, () => problem(503, 'SERVICE_UNAVAILABLE', 'AI unavailable'))
    await openDiscover()

    expect(await screen.findByText(/Recommendations could not be loaded right now/)).toBeInTheDocument()
    expect(await activities()).toBeInTheDocument()
  })
})
