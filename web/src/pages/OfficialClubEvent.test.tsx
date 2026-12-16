import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import ListingCard from '@/components/discover/ListingCard'
import type { Club } from '@/lib/club-api'
import type { ListingDraft } from '@/lib/listings-api'
import type { ListingSummary } from '@/lib/discover'
import { CATEGORIES, HIKING, LISTING_ID, listing, othersListing } from '@/test/listings'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

// Resmi kulüp etkinliği (FR-16, US-15; #32): formda kulüp seçimi, kulüp sayfasındaki düğme, rozet.

vi.mock('@/components/LocationPicker', () => ({
  default: ({ onChange }: { onChange: (point: { lat: number; lng: number }) => void }) => (
    <button type="button" onClick={() => onChange({ lat: 41.1795, lng: 28.985 })}>
      Pick test point
    </button>
  ),
}))

const OUTDOOR_ID = '33333333-3333-4333-8333-333333333333'
const CHESS_ID = '88888888-8888-4888-8888-888888888888'
const MY_ADMIN_CLUBS = 'GET /users/me/clubs?page=1&pageSize=100&role=admin'
const BADGE = { id: OUTDOOR_ID, name: 'ITU Outdoor Club', logoUrl: null }

function club(id: string, name: string, overrides: Partial<Club> = {}): Club {
  return {
    id,
    name,
    university: { id: 'itu', name: 'Istanbul Technical University' },
    description: 'Weekend hikes, camping and climbing courses.',
    logoUrl: null,
    memberCount: 12,
    status: 'active',
    createdAt: '2026-11-01T10:00:00+03:00',
    viewer: { role: 'admin', membershipRequestStatus: null },
    ...overrides,
  }
}

const page = <T,>(items: T[]) => jsonResponse({ page: 1, pageSize: 100, totalItems: items.length, items })
const ADMIN_OF_TWO = page([club(CHESS_ID, 'ITU Chess Club'), club(OUTDOOR_ID, 'ITU Outdoor Club')])

async function openCreate(path: string, extra: Parameters<typeof stubApi>[0]) {
  startSignedIn()
  const fetchMock = stubApi({
    'GET /users/me': jsonResponse(USER),
    'GET /categories': jsonResponse(CATEGORIES),
    [`GET /listings/${LISTING_ID}`]: jsonResponse(listing({ club: BADGE })),
    ...extra,
  })
  renderApp(path)
  await screen.findByRole('heading', { name: 'Create a listing' })
  await screen.findByRole('option', { name: 'Hiking' })
  return fetchMock
}

async function fillValidForm() {
  await userEvent.type(screen.getByLabelText('Title'), 'Belgrad Forest walk')
  await userEvent.selectOptions(screen.getByLabelText('Category'), HIKING)
  await userEvent.type(screen.getByLabelText('Description'), 'An easy 8 km loop.')
  fireEvent.change(screen.getByLabelText('Date'), { target: { value: '2027-01-10' } })
  fireEvent.change(screen.getByLabelText('Start time (Istanbul)'), { target: { value: '09:00' } })
  await userEvent.click(await screen.findByRole('button', { name: 'Pick test point' }))
  await userEvent.type(screen.getByLabelText('Meeting point description'), 'Neşet Suyu entrance')
}

const PARSE = 'POST /listings/parse-description'

/** Açıklamadan doldurmanın yanıtı (US-27-S1); süre ve zorluk bulunamadı. */
function hikeDraft(): ListingDraft {
  return {
    title: 'Belgrad Forest hike',
    categoryId: HIKING,
    description: 'Saturday 9am hike in Belgrad Forest, 6 people, free',
    startDate: '2027-01-09',
    startTimeOfDay: '09:00',
    startTime: '2027-01-09T09:00:00+03:00',
    durationMinutes: null,
    locationQuery: 'Belgrad Forest',
    capacity: 6,
    difficulty: null,
    cost: { type: 'free', amountPerPerson: null, currency: null },
    unfilledFields: ['durationMinutes', 'difficulty'],
  }
}

async function describeActivity() {
  await userEvent.type(
    screen.getByLabelText('Describe your activity'),
    'Saturday 9am hike in Belgrad Forest, 6 people, free',
  )
  await userEvent.click(screen.getByRole('button', { name: 'Fill the form' }))
}

/** Doldurmanın bırakmadığı zorunlu alanlar: buluşma noktası (harita). */
async function completeAfterFill() {
  await userEvent.click(await screen.findByRole('button', { name: 'Pick test point' }))
}

const publish = () => userEvent.click(screen.getByRole('button', { name: 'Publish listing' }))

function postBodies(fetchMock: ReturnType<typeof stubApi>) {
  return fetchMock.mock.calls
    .filter(([url, init]) => init?.method === 'POST' && String(url).endsWith('/listings'))
    .map(([, init]) => JSON.parse(init!.body as string))
}

describe('İlan formu: "Post as official club event"', () => {
  it('yöneticisi olunan kulüp yoksa alan görünmez ve clubId gönderilmez', async () => {
    const fetchMock = await openCreate('/listings/new', {
      [MY_ADMIN_CLUBS]: page([]),
      'POST /listings': jsonResponse(listing(), 201),
    })
    await fillValidForm()
    await publish()

    await screen.findByText('Your listing is published.')
    expect(screen.queryByLabelText('Post as official club event')).not.toBeInTheDocument()
    expect(postBodies(fetchMock)[0]).not.toHaveProperty('clubId')
  })

  it('kulüpler yüklenemezse kişisel ilan açmak engellenmez', async () => {
    await openCreate('/listings/new', { [MY_ADMIN_CLUBS]: problem(500, 'INTERNAL_ERROR', 'Something broke.') })

    expect(screen.queryByLabelText('Post as official club event')).not.toBeInTheDocument()
    expect(screen.queryByText('Something broke.')).not.toBeInTheDocument()
  })

  it('yöneticisi olunan kulüpler listelenir; seçilen kulüp istekte clubId olarak gider', async () => {
    const fetchMock = await openCreate('/listings/new', {
      [MY_ADMIN_CLUBS]: ADMIN_OF_TWO,
      'POST /listings': jsonResponse(listing({ club: BADGE }), 201),
    })
    const select = await screen.findByLabelText('Post as official club event')
    expect(select).toHaveValue('')
    expect(within(select).getAllByRole('option').map((option) => option.textContent)).toEqual([
      'No, a personal listing',
      'ITU Chess Club',
      'ITU Outdoor Club',
    ])

    await fillValidForm()
    await userEvent.selectOptions(select, OUTDOOR_ID)
    await publish()

    await screen.findByText('Your listing is published.')
    expect(postBodies(fetchMock)[0].clubId).toBe(OUTDOOR_ID)
  })

  it('?clubId ile o kulüp seçili açılır', async () => {
    const fetchMock = await openCreate(`/listings/new?clubId=${OUTDOOR_ID}`, {
      [MY_ADMIN_CLUBS]: ADMIN_OF_TWO,
      'POST /listings': jsonResponse(listing({ club: BADGE }), 201),
    })
    expect(await screen.findByLabelText('Post as official club event')).toHaveValue(OUTDOOR_ID)

    await fillValidForm()
    await publish()

    await screen.findByText('Your listing is published.')
    expect(postBodies(fetchMock)[0].clubId).toBe(OUTDOOR_ID)
  })

  it('?clubId yöneticisi olunmayan bir kulüpse seçim kaldırılır ve nedeni söylenir', async () => {
    await openCreate(`/listings/new?clubId=${OUTDOOR_ID}`, {
      [MY_ADMIN_CLUBS]: page([club(CHESS_ID, 'ITU Chess Club')]),
    })

    expect(
      await screen.findByText('You can post official events only for active clubs you manage.'),
    ).toBeInTheDocument()
    expect(screen.getByLabelText('Post as official club event')).toHaveValue('')
  })

  it('403: sunucunun açıklaması gösterilir', async () => {
    await openCreate(`/listings/new?clubId=${OUTDOOR_ID}`, {
      [MY_ADMIN_CLUBS]: ADMIN_OF_TWO,
      'POST /listings': problem(403, 'FORBIDDEN', 'Only administrators of the club can publish its official events.'),
    })
    await screen.findByLabelText('Post as official club event')
    await fillValidForm()
    await publish()

    expect(
      await screen.findByText('Only administrators of the club can publish its official events.'),
    ).toBeInTheDocument()
  })

  it('422 clubId alan hatası kulüp alanının altında gösterilir', async () => {
    await openCreate(`/listings/new?clubId=${OUTDOOR_ID}`, {
      [MY_ADMIN_CLUBS]: ADMIN_OF_TWO,
      'POST /listings': problem(422, 'VALIDATION_ERROR', 'Check the fields.', [
        { field: 'clubId', code: 'unknown_club', message: 'This club does not exist.' },
      ]),
    })
    await screen.findByLabelText('Post as official club event')
    await fillValidForm()
    await publish()

    expect(await screen.findByText('This club does not exist.')).toBeInTheDocument()
    expect(screen.getByLabelText('Post as official club event')).toHaveAttribute('aria-invalid', 'true')
  })

  it('"Members of this club" yalnızca kulüp seçiliyken sunulur ve istekte gider', async () => {
    const fetchMock = await openCreate('/listings/new', {
      [MY_ADMIN_CLUBS]: ADMIN_OF_TWO,
      'POST /listings': jsonResponse(listing({ club: BADGE, audience: 'club_members' }), 201),
    })
    const clubSelect = await screen.findByLabelText('Post as official club event')
    const audience = screen.getByLabelText('Who can join')
    expect(within(audience).queryByRole('option', { name: 'Members of this club' })).not.toBeInTheDocument()

    await fillValidForm()
    await userEvent.selectOptions(clubSelect, OUTDOOR_ID)
    await userEvent.selectOptions(audience, 'club_members')
    await publish()

    await screen.findByText('Your listing is published.')
    expect(postBodies(fetchMock)[0]).toMatchObject({
      clubId: OUTDOOR_ID,
      audience: 'club_members',
      restrictedUniversityId: null,
    })
  })

  it('kulüp seçimi kalkınca kitle "Everyone"a döner ve bu söylenir', async () => {
    await openCreate(`/listings/new?clubId=${OUTDOOR_ID}`, { [MY_ADMIN_CLUBS]: ADMIN_OF_TWO })
    const clubSelect = await screen.findByLabelText('Post as official club event')
    const audience = screen.getByLabelText('Who can join')
    await userEvent.selectOptions(audience, 'club_members')

    await userEvent.selectOptions(clubSelect, '')

    expect(audience).toHaveValue('everyone')
    expect(within(audience).queryByRole('option', { name: 'Members of this club' })).not.toBeInTheDocument()
    expect(screen.getByText(/set back to Everyone/)).toBeInTheDocument()
  })

  it('başka kulübe geçince "Members of this club" seçili kalır', async () => {
    await openCreate(`/listings/new?clubId=${OUTDOOR_ID}`, { [MY_ADMIN_CLUBS]: ADMIN_OF_TWO })
    const clubSelect = await screen.findByLabelText('Post as official club event')
    const audience = screen.getByLabelText('Who can join')
    await userEvent.selectOptions(audience, 'club_members')

    await userEvent.selectOptions(clubSelect, CHESS_ID)

    expect(audience).toHaveValue('club_members')
    expect(screen.queryByText(/set back to Everyone/)).not.toBeInTheDocument()
  })

  it('?clubId ile gelinip form değişmeden açıklamadan doldurulunca kulüp kalır', async () => {
    const fetchMock = await openCreate(`/listings/new?clubId=${OUTDOOR_ID}`, {
      [MY_ADMIN_CLUBS]: ADMIN_OF_TWO,
      [PARSE]: jsonResponse(hikeDraft()),
      'POST /listings': jsonResponse(listing({ club: BADGE }), 201),
    })
    const clubSelect = await screen.findByLabelText('Post as official club event')
    expect(clubSelect).toHaveValue(OUTDOOR_ID)

    await describeActivity()
    await screen.findByText(/We filled 7 fields/)

    // Kulüp alanı yazılan bir değer sayılmaz: üzerine yazma onayı istenmez.
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(clubSelect).toHaveValue(OUTDOOR_ID)
    await completeAfterFill()
    await publish()
    await screen.findByText('Your listing is published.')
    expect(postBodies(fetchMock)[0].clubId).toBe(OUTDOOR_ID)
  })

  it('kulüp sayfasından gelinip doldurulunca kulüp ve "Members of this club" korunur', async () => {
    const fetchMock = await openCreate(`/listings/new?clubId=${OUTDOOR_ID}`, {
      [MY_ADMIN_CLUBS]: ADMIN_OF_TWO,
      [PARSE]: jsonResponse(hikeDraft()),
      'POST /listings': jsonResponse(listing({ club: BADGE, audience: 'club_members' }), 201),
    })
    const categoryCalls = () =>
      fetchMock.mock.calls.filter(([url]) => String(url).endsWith('/categories')).length
    const clubSelect = await screen.findByLabelText('Post as official club event')
    const audience = screen.getByLabelText('Who can join')
    await userEvent.selectOptions(audience, 'club_members')

    await describeActivity()
    await screen.findByText(/We filled 7 fields/)

    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    // Form yeniden kurulmadı (#137): aynı alanlar, kategoriler bir kez istendi.
    expect(screen.getByLabelText('Post as official club event')).toBe(clubSelect)
    expect(categoryCalls()).toBe(1)
    expect(clubSelect).toHaveValue(OUTDOOR_ID)
    expect(audience).toHaveValue('club_members')
    expect(screen.getByLabelText('Title')).toHaveValue('Belgrad Forest hike')

    await completeAfterFill()
    await publish()
    await screen.findByText('Your listing is published.')
    expect(postBodies(fetchMock)[0]).toMatchObject({ clubId: OUTDOOR_ID, audience: 'club_members' })
  })

  it('bağlantıdaki kulüp değişince form yeniden kurulmadan o kulüp seçilir', async () => {
    startSignedIn()
    const fetchMock = stubApi({
      'GET /users/me': jsonResponse(USER),
      'GET /categories': jsonResponse(CATEGORIES),
      [MY_ADMIN_CLUBS]: ADMIN_OF_TWO,
    })
    const router = renderApp(`/listings/new?clubId=${OUTDOOR_ID}`)
    const clubSelect = await screen.findByLabelText('Post as official club event')
    await screen.findByRole('option', { name: 'Hiking' })
    expect(clubSelect).toHaveValue(OUTDOOR_ID)
    await userEvent.type(screen.getByLabelText('Title'), 'Chess night')

    await router.navigate(`/listings/new?clubId=${CHESS_ID}`)
    await waitFor(() => expect(clubSelect).toHaveValue(CHESS_ID))
    expect(screen.getByLabelText('Post as official club event')).toBe(clubSelect)
    expect(screen.getByLabelText('Title')).toHaveValue('Chess night')

    await router.navigate('/listings/new')
    await waitFor(() => expect(clubSelect).toHaveValue(''))
    const categoryCalls = fetchMock.mock.calls.filter(([url]) =>
      String(url).endsWith('/categories'),
    ).length
    expect(categoryCalls).toBe(1)
  })

  it('düzenlemede kulüp değiştirilemez: yalnızca rozet görünür, PATCH clubId içermez', async () => {
    startSignedIn()
    const fetchMock = stubApi({
      'GET /users/me': jsonResponse(USER),
      'GET /categories': jsonResponse(CATEGORIES),
      [`GET /listings/${LISTING_ID}`]: jsonResponse(listing({ club: BADGE })),
      [`PATCH /listings/${LISTING_ID}`]: jsonResponse(listing({ club: BADGE })),
    })
    renderApp(`/listings/${LISTING_ID}/edit`)
    await screen.findByRole('heading', { name: 'Edit listing' })

    const note = screen.getByRole('note')
    expect(within(note).getByRole('link', { name: 'ITU Outdoor Club' })).toHaveAttribute('href', `/clubs/${OUTDOOR_ID}`)
    expect(screen.queryByLabelText('Post as official club event')).not.toBeInTheDocument()

    await userEvent.clear(screen.getByLabelText('Title'))
    await userEvent.type(screen.getByLabelText('Title'), 'Renamed walk')
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }))

    await screen.findByRole('heading', { name: 'Belgrad Forest walk' })
    const patches = fetchMock.mock.calls
      .filter(([, init]) => init?.method === 'PATCH')
      .map(([, init]) => JSON.parse(init!.body as string))
    expect(patches).toEqual([{ title: 'Renamed walk' }])
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes('/users/me/clubs'))).toBe(false)
  })
})

describe('ClubPage: "Create official event"', () => {
  function openClub(overrides: Partial<Club>) {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [`GET /clubs/${OUTDOOR_ID}`]: jsonResponse(club(OUTDOOR_ID, 'ITU Outdoor Club', overrides)),
      'GET /listings': page([]),
      [`GET /clubs/${OUTDOOR_ID}/members`]: page([]),
      [`GET /clubs/${OUTDOOR_ID}/membership-requests`]: page([]),
    })
    renderApp(`/clubs/${OUTDOOR_ID}`)
    return screen.findByRole('heading', { name: 'ITU Outdoor Club' })
  }

  it('aktif kulübün yöneticisi düğmeyi görür; form o kulüp seçili açılır', async () => {
    await openClub({})
    const button = await screen.findByRole('link', { name: 'Create official event' })
    expect(button).toHaveAttribute('href', `/listings/new?clubId=${OUTDOOR_ID}`)
  })

  it('üye düğmeyi görmez', async () => {
    await openClub({ viewer: { role: 'member', membershipRequestStatus: 'accepted' } })
    expect(screen.queryByRole('link', { name: 'Create official event' })).not.toBeInTheDocument()
  })

  it('onay bekleyen kulüpte düğme yoktur', async () => {
    await openClub({ status: 'pending' })
    expect(screen.queryByRole('link', { name: 'Create official event' })).not.toBeInTheDocument()
  })
})

describe('Kulüp rozeti', () => {
  it('ilan sayfasında kulüp adı kulüp sayfasına bağlanır', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [`GET /listings/${LISTING_ID}`]: jsonResponse(othersListing({ club: BADGE })),
    })
    renderApp(`/listings/${LISTING_ID}`)

    await screen.findByRole('heading', { name: 'Belgrad Forest walk' })
    expect(screen.getByText(/Official event of/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'ITU Outdoor Club' })).toHaveAttribute('href', `/clubs/${OUTDOOR_ID}`)
  })

  it('kulübü olmayan ilanda rozet yoktur', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [`GET /listings/${LISTING_ID}`]: jsonResponse(othersListing()),
    })
    renderApp(`/listings/${LISTING_ID}`)

    await screen.findByRole('heading', { name: 'Belgrad Forest walk' })
    expect(screen.queryByText(/Official event of/)).not.toBeInTheDocument()
  })

  it('yalnızca üyelere açık ilanda detayda "Club members only" etiketi görünür', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [`GET /listings/${LISTING_ID}`]: jsonResponse(othersListing({ club: BADGE, audience: 'club_members' })),
    })
    renderApp(`/listings/${LISTING_ID}`)

    await screen.findByRole('heading', { name: 'Belgrad Forest walk' })
    expect(screen.getByText('Club members only')).toBeInTheDocument()
  })

  it('keşif kartında kulüp adı kulüp sayfasına bağlanır', () => {
    const { exactLocation: _exact, viewer: _viewer, description: _description, ...rest } = othersListing({ club: BADGE })
    void _exact
    void _viewer
    void _description
    const summary = rest as ListingSummary
    const router = createMemoryRouter([{ path: '/', element: <ListingCard listing={summary} /> }])
    render(<RouterProvider router={router} />)

    const card = screen.getByRole('article', { name: 'Belgrad Forest walk' })
    expect(within(card).getByRole('link', { name: 'ITU Outdoor Club' })).toHaveAttribute('href', `/clubs/${OUTDOOR_ID}`)
    expect(within(card).queryByText('Club members only')).not.toBeInTheDocument()
  })

  it('keşif kartında yalnızca üyelere açık ilan "Club members only" etiketini taşır', () => {
    const { exactLocation: _exact, viewer: _viewer, description: _description, ...rest } = othersListing({
      club: BADGE,
      audience: 'club_members',
    })
    void _exact
    void _viewer
    void _description
    const router = createMemoryRouter([{ path: '/', element: <ListingCard listing={rest as ListingSummary} /> }])
    render(<RouterProvider router={router} />)

    expect(screen.getByText('Club members only')).toBeInTheDocument()
  })
})
