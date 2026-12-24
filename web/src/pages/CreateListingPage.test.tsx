import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { ListingDraft } from '@/lib/listings-api'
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

  it('hatalı gönderimde ilk hatalı alana kaydırır ve odaklanır', async () => {
    const scrollIntoView = vi.fn()
    Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', {
      configurable: true,
      value: scrollIntoView,
    })
    try {
      await openForm()
      await fillValidForm()
      const duration = screen.getByLabelText('Duration (minutes)')
      await userEvent.clear(duration)
      await userEvent.type(duration, '30.5')

      await publish()

      expect(
        screen.getByText('Duration must be a whole number of minutes (15–1440).'),
      ).toBeInTheDocument()
      expect(duration).toHaveFocus()
      expect(scrollIntoView).toHaveBeenCalledWith({ behavior: 'smooth', block: 'center' })
    } finally {
      Reflect.deleteProperty(HTMLElement.prototype, 'scrollIntoView')
    }
  })

  it('alan-dışı sunucu hatasında (ör. günlük sınır 429) uyarıya kaydırır ve odaklanır', async () => {
    const scrollIntoView = vi.fn()
    Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', {
      configurable: true,
      value: scrollIntoView,
    })
    try {
      const limitMessage =
        'You can publish at most 5 listings per day. You can publish again tomorrow.'
      await openForm({
        'POST /listings': problem(429, 'DAILY_LIMIT_REACHED', limitMessage),
      })
      await fillValidForm()
      await publish()

      const alert = await screen.findByRole('alert')
      expect(alert).toHaveTextContent(limitMessage)
      expect(alert).toHaveFocus()
      expect(scrollIntoView).toHaveBeenCalledWith({ behavior: 'smooth', block: 'center' })
    } finally {
      Reflect.deleteProperty(HTMLElement.prototype, 'scrollIntoView')
    }
  })

  it('form doluyken Discover bağlantısına tıklayınca taslak uyarısı verir', async () => {
    await openForm({
      'GET /listings': jsonResponse({ page: 1, pageSize: 20, totalItems: 0, items: [] }),
    })

    await userEvent.type(screen.getByLabelText('Title'), 'Unsaved draft hike')
    await userEvent.click(screen.getByRole('link', { name: 'Discover' }))

    const dialog = await screen.findByRole('alertdialog')
    expect(dialog).toHaveTextContent('Leave without publishing?')
    expect(dialog).toHaveTextContent('You have unsaved changes in this listing.')

    await userEvent.click(within(dialog).getByRole('button', { name: 'Stay on page' }))
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(screen.getByLabelText('Title')).toHaveValue('Unsaved draft hike')

    await userEvent.click(screen.getByRole('link', { name: 'Discover' }))
    const leaveDialog = await screen.findByRole('alertdialog')
    await userEvent.click(within(leaveDialog).getByRole('button', { name: 'Leave page' }))

    expect(await screen.findByRole('heading', { name: 'Find your next activity' })).toBeInTheDocument()
  })

  it('dokunulmamış formdan Discover sayfasına uyarı vermeden geçer', async () => {
    await openForm({
      'GET /listings': jsonResponse({ page: 1, pageSize: 20, totalItems: 0, items: [] }),
    })

    await userEvent.click(screen.getByRole('link', { name: 'Discover' }))
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: 'Find your next activity' })).toBeInTheDocument()
  })
})

// ───────── açıklamadan doldurma (US-27) ─────────

const HIKE_TEXT = 'Saturday 9am hike in Belgrad Forest, 6 people, free'

/** Backend'in US-27-S1 yanıtı (tests/backend/listing_ai/test_us27_scenarios.py), gelecekteki bir tarihle. */
function draft(overrides: Partial<ListingDraft> = {}): ListingDraft {
  return {
    title: 'Belgrad Forest hike',
    categoryId: HIKING,
    description: HIKE_TEXT,
    startDate: '2027-01-09',
    startTimeOfDay: '09:00',
    startTime: '2027-01-09T09:00:00+03:00',
    durationMinutes: null,
    locationQuery: 'Belgrad Forest',
    capacity: 6,
    difficulty: null,
    cost: { type: 'free', amountPerPerson: null, currency: null },
    unfilledFields: ['durationMinutes', 'difficulty'],
    ...overrides,
  }
}

const PARSE = 'POST /listings/parse-description'

async function describeActivity(text = HIKE_TEXT) {
  await userEvent.type(screen.getByLabelText('Describe your activity'), text)
  await userEvent.click(screen.getByRole('button', { name: 'Fill the form' }))
}

function parseBodies(fetchMock: ReturnType<typeof setup>) {
  return fetchMock.mock.calls
    .filter(([url]) => String(url).endsWith('/listings/parse-description'))
    .map(([, init]) => JSON.parse(init!.body as string))
}

describe('CreateListingPage: açıklamadan doldurma (US-27)', () => {
  it('US-27-S1: açıklamadan formu doldurur, özet gösterir ve hiçbir şey yayımlamaz', async () => {
    const fetchMock = await openForm({ [PARSE]: jsonResponse(draft()) })

    await describeActivity(`  ${HIKE_TEXT}  `)

    expect(
      await screen.findByText('We filled 7 fields. Check everything before publishing.'),
    ).toBeInTheDocument()
    expect(parseBodies(fetchMock)).toEqual([{ text: HIKE_TEXT }])
    expect(screen.getByLabelText('Title')).toHaveValue('Belgrad Forest hike')
    expect(screen.getByLabelText('Category')).toHaveValue(HIKING)
    expect(screen.getByLabelText('Description')).toHaveValue(HIKE_TEXT)
    expect(screen.getByLabelText('Date')).toHaveValue('2027-01-09')
    expect(screen.getByLabelText('Start time (Istanbul)')).toHaveValue('09:00')
    expect(screen.getByLabelText('Capacity')).toHaveValue(6)
    expect(screen.getByLabelText('Free')).toBeChecked()
    // Yer adı koordinat değil: açıklama alanına yazılır, nokta haritadan seçilmeli.
    expect(screen.getByLabelText('Meeting point description')).toHaveValue('Belgrad Forest')
    expect(screen.getByText('Pick the exact point on the map.')).toBeInTheDocument()
    expect(postBodies(fetchMock)).toEqual([])
  })

  it('US-27-S1: doldurulan form düzenlenip yayımlanır', async () => {
    const fetchMock = await openForm({
      [PARSE]: jsonResponse(draft()),
      'POST /listings': jsonResponse(listing(), 201),
    })
    await describeActivity()
    await screen.findByText(/We filled/)

    const title = screen.getByLabelText('Title')
    await userEvent.clear(title)
    await userEvent.type(title, 'Belgrad Forest morning hike')
    await userEvent.click(await screen.findByRole('button', { name: 'Pick test point' }))
    await publish()

    expect(await screen.findByText('Your listing is published.')).toBeInTheDocument()
    expect(postBodies(fetchMock)).toEqual([
      {
        title: 'Belgrad Forest morning hike',
        categoryId: HIKING,
        description: HIKE_TEXT,
        startTime: '2027-01-09T09:00:00+03:00',
        durationMinutes: 120,
        location: { lat: 41.1795, lng: 28.985, address: 'Belgrad Forest' },
        capacity: 6,
        difficulty: 'beginner',
        requirements: null,
        cost: { type: 'free' },
        joinMode: 'approval_required',
        audience: 'everyone',
        restrictedUniversityId: null,
      },
    ])
  })

  it('US-27-S1: doldurulamayan alanlar formda uyarıyla vurgulanır, alan değişince uyarı kalkar', async () => {
    await openForm({ [PARSE]: jsonResponse(draft()) })
    await describeActivity()
    await screen.findByText(/We filled/)

    const duration = screen.getByLabelText('Duration (minutes)')
    expect(duration).toHaveAccessibleDescription(
      'Not found in your description. Check this value.',
    )
    expect(screen.getByLabelText('Difficulty')).toHaveAccessibleDescription(
      'Not found in your description. Check this value.',
    )
    expect(screen.getByLabelText('Title')).not.toHaveAccessibleDescription(/Not found/)

    await userEvent.clear(duration)
    await userEvent.type(duration, '180')
    // Uyarı kalkınca alan yeniden kurulmaz: odak ve yazılan değer yerinde kalır.
    expect(duration).toHaveFocus()
    expect(duration).toHaveValue(180)
    expect(duration).not.toHaveAccessibleDescription(/Not found/)
  })

  it('doldurmada form yeniden kurulmaz: kategoriler yeniden istenmez, harita yerinde kalır', async () => {
    const drafts = [draft(), draft({ title: null, unfilledFields: ['title'] })]
    const fetchMock = await openForm({
      [PARSE]: async () => jsonResponse(drafts.shift()!),
    })
    const categoryCalls = () =>
      fetchMock.mock.calls.filter(([url]) => String(url).endsWith('/categories')).length
    const map = await screen.findByRole('button', { name: 'Pick test point' })
    // Önceki hatalar doldurmayla temizlenir.
    await publish()
    expect(screen.getByText('Check the highlighted fields.')).toBeInTheDocument()

    await describeActivity()
    await screen.findByText(/We filled 7 fields/)
    expect(screen.queryByText('Check the highlighted fields.')).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Fill the form' }))
    await screen.findByText(/We filled 6 fields/)

    expect(categoryCalls()).toBe(1)
    expect(map).toBeInTheDocument()
    expect(screen.getByLabelText('Category')).toHaveValue(HIKING)
    // İkinci taslakta başlık yok: ilk doldurmanın değeri kalır, uyarısı gösterilir.
    expect(screen.getByLabelText('Title')).toHaveValue('Belgrad Forest hike')
    expect(screen.getByLabelText('Title')).toHaveAccessibleDescription(
      'Not found in your description. Fill it in.',
    )
  })

  it('US-27-S1: açıklama bulunamazsa Description alanı da uyarıyla vurgulanır', async () => {
    await openForm({
      [PARSE]: jsonResponse(draft({ description: null, unfilledFields: ['description'] })),
    })
    await describeActivity()
    await screen.findByText(/We filled/)

    const description = screen.getByLabelText('Description')
    expect(description).toHaveAccessibleDescription('Not found in your description. Fill it in.')
    expect(description.closest('[data-note]')).not.toBeNull()

    await userEvent.type(description, 'An easy loop.')
    // Uyarı kalkınca vurgu da kalkar; alan yeniden kurulmaz, odak yerinde kalır.
    expect(description).toHaveFocus()
    expect(description.closest('[data-note]')).toBeNull()
    expect(description).toHaveAccessibleDescription('13 / 2000 characters.')
  })

  it('US-27-S6: yalnızca tarih belliyse tarih yazılır, saat boş kalır ve saat istenir', async () => {
    await openForm({
      [PARSE]: jsonResponse(
        draft({
          startTimeOfDay: null,
          startTime: null,
          unfilledFields: ['startTimeOfDay', 'startTime', 'durationMinutes', 'difficulty'],
        }),
      ),
    })
    await describeActivity('Saturday morning hike in Belgrad Forest')
    await screen.findByText(/We filled/)

    expect(screen.getByLabelText('Date')).toHaveValue('2027-01-09')
    const time = screen.getByLabelText('Start time (Istanbul)')
    expect(time).toHaveValue('')
    expect(time).toHaveAccessibleDescription(
      'Your description gives the date but not the time. Choose the start time.',
    )

    await publish()
    expect(screen.getByText('Choose the start time.')).toBeInTheDocument()
  })

  it('US-27-S2: tarih yoksa saat yazılır ve tarih istenir', async () => {
    await openForm({
      [PARSE]: jsonResponse(
        draft({ startDate: null, startTime: null, unfilledFields: ['startDate', 'startTime'] }),
      ),
    })
    await describeActivity('9am hike in Belgrad Forest, 6 people, free')
    await screen.findByText(/We filled/)

    expect(screen.getByLabelText('Start time (Istanbul)')).toHaveValue('09:00')
    expect(screen.getByLabelText('Date')).toHaveAccessibleDescription(
      'Your description gives the time but not the date. Choose the date.',
    )
  })

  it('US-27-S4: yapay zekâ kullanılamıyorsa (503) mesaj gösterir, form elle doldurulur', async () => {
    const fetchMock = await openForm({
      [PARSE]: problem(503, 'AI_SERVICE_UNAVAILABLE', 'Auto-fill unavailable'),
      'POST /listings': jsonResponse(listing(), 201),
    })
    await describeActivity()

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'AI is unavailable right now. Fill the form manually.',
    )
    expect(screen.getByRole('button', { name: 'Fill the form' })).toBeEnabled()
    await fillValidForm()
    await publish()
    expect(await screen.findByText('Your listing is published.')).toBeInTheDocument()
    expect(postBodies(fetchMock)).toHaveLength(1)
  })

  it('US-27-S4: ağ hatasında da aynı mesajı gösterir', async () => {
    await openForm({
      [PARSE]: () => Promise.reject(new TypeError('Failed to fetch')),
    })
    await describeActivity()

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'AI is unavailable right now. Fill the form manually.',
    )
    expect(screen.getByLabelText('Title')).toBeEnabled()
  })

  it('günlük sınır (429) aşılınca formu elle doldurmasını söyler', async () => {
    await openForm({
      [PARSE]: problem(429, 'DAILY_LIMIT_REACHED', 'Daily limit reached'),
    })
    await describeActivity()

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Daily limit reached. Fill the form manually.',
    )
    expect(screen.getByRole('button', { name: 'Fill the form' })).toBeEnabled()
  })

  it('metin uzunluğu: sunucunun 422 hatası kutunun altında gösterilir', async () => {
    await openForm({
      [PARSE]: problem(422, 'VALIDATION_FAILED', 'Invalid request', [
        { field: 'text', code: 'too_short', message: 'String should have at least 10 characters' },
      ]),
    })
    await describeActivity()

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Describe your activity in 10–1000 characters.',
    )
    expect(screen.getByLabelText('Describe your activity')).toHaveAttribute('aria-invalid', 'true')
  })

  it('metin uzunluğu: 10 karakterden kısa metin istek göndermeden reddedilir, sayaç kırpılmış uzunluğu gösterir', async () => {
    const fetchMock = await openForm()
    await describeActivity('   short   ')

    expect(screen.getByText('5 / 1000 characters')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Describe your activity in 10–1000 characters.',
    )
    expect(parseBodies(fetchMock)).toEqual([])
  })

  it('istek sürerken düğme kilitlidir; çift tıklama tek istek gönderir', async () => {
    let answer: (response: Response) => void = () => {}
    const fetchMock = await openForm({
      [PARSE]: () => new Promise<Response>((resolve) => (answer = resolve)),
    })
    await userEvent.type(screen.getByLabelText('Describe your activity'), HIKE_TEXT)
    await userEvent.dblClick(screen.getByRole('button', { name: 'Fill the form' }))

    expect(screen.getByRole('button', { name: 'Filling the form…' })).toBeDisabled()
    // İstek sürerken form kullanılabilir.
    expect(screen.getByLabelText('Title')).toBeEnabled()
    expect(parseBodies(fetchMock)).toHaveLength(1)

    await act(async () => answer(jsonResponse(draft())))
    expect(await screen.findByText(/We filled/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Fill the form' })).toBeEnabled()
  })

  it('kullanıcının yazdığı değerlerin üzerine yazmadan önce onay ister', async () => {
    await openForm({ [PARSE]: jsonResponse(draft()) })
    await userEvent.type(screen.getByLabelText('Title'), 'My forest walk')
    await userEvent.type(screen.getByLabelText('Requirements'), 'Good shoes')

    await describeActivity()
    const dialog = await screen.findByRole('alertdialog')
    expect(dialog).toHaveTextContent('This replaces what you entered in: Title. Replace it?')

    // Vazgeçince form olduğu gibi kalır.
    await userEvent.click(within(dialog).getByRole('button', { name: 'Keep my entries' }))
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(screen.getByLabelText('Title')).toHaveValue('My forest walk')
    expect(screen.getByLabelText('Capacity')).toHaveValue(8)

    // Onaylayınca taslak yazılır; taslakta olmayan alanlar (gereksinimler) korunur.
    await userEvent.click(screen.getByRole('button', { name: 'Fill the form' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Replace' }))
    expect(screen.getByLabelText('Title')).toHaveValue('Belgrad Forest hike')
    expect(screen.getByLabelText('Capacity')).toHaveValue(6)
    expect(screen.getByLabelText('Requirements')).toHaveValue('Good shoes')
    expect(screen.getByText(/We filled 7 fields/)).toBeInTheDocument()
  })

  it('onay beklerken yeni istek hata dönerse eski taslağın onayı kalmaz', async () => {
    const answers = [
      jsonResponse(draft()),
      problem(503, 'AI_SERVICE_UNAVAILABLE', 'Auto-fill unavailable'),
    ]
    await openForm({ [PARSE]: async () => answers.shift()! })
    await userEvent.type(screen.getByLabelText('Title'), 'My forest walk')
    await describeActivity()
    expect(await screen.findByRole('alertdialog')).toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('Describe your activity'), ' with friends')
    await userEvent.click(screen.getByRole('button', { name: 'Fill the form' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'AI is unavailable right now. Fill the form manually.',
    )
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(screen.getByLabelText('Title')).toHaveValue('My forest walk')
  })

  it('istek sürerken forma yazılan değer, yanıt gelince sorulmadan silinmez', async () => {
    let answer: (response: Response) => void = () => {}
    await openForm({ [PARSE]: () => new Promise<Response>((resolve) => (answer = resolve)) })
    await describeActivity()

    await userEvent.type(screen.getByLabelText('Title'), 'Typed while waiting')
    await act(async () => answer(jsonResponse(draft())))

    expect(await screen.findByRole('alertdialog')).toHaveTextContent('Title')
    expect(screen.getByLabelText('Title')).toHaveValue('Typed while waiting')
  })

  it('açıklamada hiçbir bilgi bulunamazsa bunu söyler', async () => {
    await openForm({
      [PARSE]: jsonResponse(
        draft({
          title: null,
          categoryId: null,
          description: null,
          startDate: null,
          startTimeOfDay: null,
          startTime: null,
          locationQuery: null,
          capacity: null,
          cost: null,
          unfilledFields: [],
        }),
      ),
    })
    await describeActivity('something something')

    expect(
      await screen.findByText(
        'We could not find any details in your description. Fill the form manually.',
      ),
    ).toBeInTheDocument()
  })

  it('düzenleme sayfasında açıklama kutusu yoktur', async () => {
    setup()
    renderApp(`/listings/${LISTING_ID}/edit`)
    await screen.findByRole('heading', { name: 'Edit listing' })

    expect(screen.queryByLabelText('Describe your activity')).not.toBeInTheDocument()
  })
})

describe('CreateListingPage: en az katılımcı (#171)', () => {
  const field = () => screen.getByLabelText('Minimum participants (optional)')

  it('alan isteğe bağlıdır ve yardım metnini gösterir; boşsa gönderilmez', async () => {
    const fetchMock = await openForm({ 'POST /listings': jsonResponse(listing(), 201) })

    expect(field()).toHaveValue(null)
    expect(
      screen.getByText(/If fewer people have joined 3 hours before the start, the activity is cancelled automatically\./),
    ).toBeInTheDocument()
    await fillValidForm()
    await publish()

    await waitFor(() => expect(postBodies(fetchMock)).toHaveLength(1))
    expect(postBodies(fetchMock)[0]).not.toHaveProperty('minParticipants')
  })

  it('girilen değeri gönderir', async () => {
    const fetchMock = await openForm({ 'POST /listings': jsonResponse(listing(), 201) })
    await fillValidForm()
    await userEvent.type(field(), '6')
    await publish()

    await waitFor(() => expect(postBodies(fetchMock)).toHaveLength(1))
    expect(postBodies(fetchMock)[0].minParticipants).toBe(6)
  })

  it('kapasiteden büyük değeri göndermeden reddeder', async () => {
    const fetchMock = await openForm()
    await fillValidForm()
    await userEvent.type(field(), '9') // kapasite 8

    await publish()

    expect(
      screen.getByText('The minimum number of participants cannot be higher than the capacity.'),
    ).toBeInTheDocument()
    expect(postBodies(fetchMock)).toEqual([])
  })

  it('sunucunun alan hatasını alanın altında gösterir', async () => {
    const message =
      'The minimum number of participants cannot be set or changed less than 3 hours before the start.'
    await openForm({
      'POST /listings': problem(422, 'VALIDATION_ERROR', 'Check the fields.', [
        { field: 'minParticipants', code: 'min_participants_too_late', message },
      ]),
    })
    await fillValidForm()
    await userEvent.type(field(), '4')
    await publish()

    expect(await screen.findByText(message)).toBeInTheDocument()
    expect(field()).toHaveAttribute('aria-invalid', 'true')
  })
})
