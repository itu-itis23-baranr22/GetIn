import { fireEvent, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { CATEGORIES, HIKING, LISTING_ID, listing } from '@/test/listings'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

// Leaflet jsdom'da çizilemez: harita yerine sabit bir nokta seçen düğme.
vi.mock('@/components/LocationPicker', () => ({
  default: ({ onChange }: { onChange: (point: { lat: number; lng: number }) => void }) => (
    <button type="button" onClick={() => onChange({ lat: 41.1795, lng: 28.985 })}>
      Pick test point
    </button>
  ),
}))

function setup(extra: Parameters<typeof stubApi>[0] = {}) {
  startSignedIn()
  return stubApi({
    'GET /users/me': jsonResponse(USER),
    'GET /categories': jsonResponse(CATEGORIES),
    'GET /universities': jsonResponse({ items: [{ id: 'itu', name: 'ITU' }] }),
    [`GET /listings/${LISTING_ID}`]: jsonResponse(listing()),
    ...extra,
  })
}

async function openForm(extra: Parameters<typeof stubApi>[0] = {}) {
  const fetchMock = setup(extra)
  renderApp('/listings/new')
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

const publish = () => userEvent.click(screen.getByRole('button', { name: 'Publish listing' }))

function postBodies(fetchMock: ReturnType<typeof setup>) {
  return fetchMock.mock.calls
    .filter(([url, init]) => init?.method === 'POST' && String(url).endsWith('/listings'))
    .map(([, init]) => JSON.parse(init!.body as string))
}

describe('CreateListingPage', () => {
  it('menüdeki "Create listing" bağlantısı formu açar', async () => {
    setup()
    renderApp('/')
    await userEvent.click(await screen.findByRole('link', { name: 'Create listing' }))
    expect(await screen.findByRole('heading', { name: 'Create a listing' })).toBeInTheDocument()
  })

  it('giriş yapmamış ziyaretçiyi girişe yönlendirir', async () => {
    stubApi({})
    renderApp('/listings/new')
    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
  })

  it('eksik alanları gösterir ve istek göndermez', async () => {
    const fetchMock = await openForm()
    await publish()

    expect(screen.getByText('Check the highlighted fields.')).toBeInTheDocument()
    expect(screen.getByText('Choose a category.')).toBeInTheDocument()
    expect(screen.getByText('Pick the meeting point on the map.')).toBeInTheDocument()
    expect(screen.getByText('Describe the meeting point.')).toBeInTheDocument()
    expect(postBodies(fetchMock)).toEqual([])
  })

  it('ilanı İstanbul saatiyle yayımlar ve ilan sayfasına gider', async () => {
    const fetchMock = await openForm({ 'POST /listings': jsonResponse(listing(), 201) })
    await fillValidForm()
    await userEvent.click(screen.getByLabelText('Estimated cost per person'))
    await userEvent.type(screen.getByLabelText('Amount per person (TRY)'), '150')
    await userEvent.click(screen.getByLabelText('Anyone can join right away'))
    await publish()

    expect(await screen.findByText('Your listing is published.')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Belgrad Forest walk' })).toBeInTheDocument()
    expect(postBodies(fetchMock)).toEqual([
      {
        title: 'Belgrad Forest walk',
        categoryId: HIKING,
        description: 'An easy 8 km loop.',
        startTime: '2027-01-10T09:00:00+03:00',
        durationMinutes: 120,
        location: { lat: 41.1795, lng: 28.985, address: 'Neşet Suyu entrance' },
        capacity: 8,
        difficulty: 'beginner',
        requirements: null,
        cost: { type: 'estimated', amountPerPerson: 150 },
        joinMode: 'open',
        audience: 'everyone',
        restrictedUniversityId: null,
      },
    ])
  })

  it('tek üniversite seçilince üniversite listesi yüklenir ve zorunlu olur', async () => {
    await openForm()
    await fillValidForm()
    await userEvent.selectOptions(screen.getByLabelText('Who can join'), 'one_university')
    expect(await screen.findByRole('option', { name: 'ITU' })).toBeInTheDocument()

    await publish()
    expect(screen.getByText('Choose the university whose students can join.')).toBeInTheDocument()
  })

  it('sunucunun alan hatasını ilgili alanın altında gösterir', async () => {
    await openForm({
      'POST /listings': problem(422, 'VALIDATION_ERROR', 'Invalid listing', [
        { field: 'startTime', code: 'past', message: 'The start time must be in the future.' },
      ]),
    })
    await fillValidForm()
    await publish()

    expect(await screen.findByText('The start time must be in the future.')).toBeInTheDocument()
    expect(screen.getByText('Check the highlighted fields.')).toBeInTheDocument()
    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Publish listing' })).toBeEnabled(),
    )
  })
})
