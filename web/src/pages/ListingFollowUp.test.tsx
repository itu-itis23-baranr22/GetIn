import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { ListingDetail, UserSummary } from '@/lib/listings-api'
import type { Attendance, RatingTasks } from '@/lib/ratings-api'
import { LISTING_ID, listing, othersListing } from '@/test/listings'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

// İlan 10 Ocak 09:00'da başlar, 150 dk sürer: E = 10 Ocak 11:30 (İstanbul).
// Yoklama 11 Ocak 11:30'a kadar; puanlama ve itiraz 13 Ocak 11:30'a kadar.
const NOW = new Date('2027-01-12T12:00:00+03:00')

const ATTENDANCE_CLOSES = '2027-01-11T11:30:00+03:00'
const RATING_CLOSES = '2027-01-13T11:30:00+03:00'

function person(id: string, displayName: string): UserSummary {
  return {
    id,
    displayName,
    photoUrl: null,
    verifiedStudent: null,
    trust: { score: null, ratingCount: 0, isNewMember: true, oftenCancels: false },
  }
}

const GRACE = person('55555555-5555-4555-8555-555555555555', 'Grace Hopper')
const ALAN = person('66666666-6666-4666-8666-666666666666', 'Alan Turing')

const PATH = `/listings/${LISTING_ID}`

function setup(current: ListingDetail, extra: Parameters<typeof stubApi>[0] = {}) {
  startSignedIn()
  return stubApi({
    'GET /users/me': jsonResponse(USER),
    [`GET ${PATH}`]: jsonResponse(current),
    ...extra,
  })
}

function bodiesOf(fetchMock: ReturnType<typeof setup>, method: string, suffix: string) {
  return fetchMock.mock.calls
    .filter(([url, init]) => init?.method === method && String(url).endsWith(suffix))
    .map(([, init]) => JSON.parse(init!.body as string))
}

const completed = (overrides: Partial<ListingDetail> = {}) =>
  listing({ status: 'completed', ...overrides })

const tasks = (overrides: Partial<RatingTasks> = {}): RatingTasks => ({
  windowOpen: true,
  windowClosesAt: RATING_CLOSES,
  attendees: [
    { user: GRACE, ratedByMe: false },
    { user: ALAN, ratedByMe: true },
  ],
  ...overrides,
})

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'], now: NOW })
})

describe('Yoklama (US-39)', () => {
  const attendance = (overrides: Partial<Attendance> = {}): Attendance => ({
    windowClosesAt: ATTENDANCE_CLOSES,
    finalized: false,
    entries: [
      { user: GRACE, status: 'unmarked' },
      { user: ALAN, status: 'attended' },
    ],
    ...overrides,
  })

  it('organizatör katılımcıları işaretler; yalnızca değişenler gönderilir', async () => {
    vi.setSystemTime(new Date('2027-01-10T15:00:00+03:00'))
    const fetchMock = setup(completed(), {
      [`GET ${PATH}/attendance`]: jsonResponse(attendance()),
      [`PUT ${PATH}/attendance`]: jsonResponse(
        attendance({
          entries: [
            { user: GRACE, status: 'no_show' },
            { user: ALAN, status: 'attended' },
          ],
        }),
      ),
      [`GET ${PATH}/ratings/mine`]: jsonResponse(
        tasks({ windowOpen: false, attendees: [] }),
      ),
    })
    renderApp(PATH)

    const panel = await screen.findByRole('region', { name: 'Attendance' })
    expect(
      await within(panel).findByText(/Anyone you do not mark counts as attended/),
    ).toBeInTheDocument()
    const save = within(panel).getByRole('button', { name: 'Save attendance' })
    expect(save).toBeDisabled()

    const grace = within(panel).getByRole('group', { name: 'Grace Hopper' })
    await userEvent.click(within(grace).getByLabelText('No-show'))
    await userEvent.click(save)

    expect(await within(panel).findByText('Attendance saved.')).toBeInTheDocument()
    expect(bodiesOf(fetchMock, 'PUT', '/attendance')).toEqual([
      { entries: [{ userId: GRACE.id, status: 'no_show' }] },
    ])
    expect(within(grace).getByLabelText('No-show')).toBeChecked()
  })

  it('kesinleşmiş yoklama salt okunurdur', async () => {
    setup(completed(), {
      [`GET ${PATH}/attendance`]: jsonResponse(
        attendance({
          finalized: true,
          entries: [
            { user: GRACE, status: 'no_show' },
            { user: ALAN, status: 'attended' },
          ],
        }),
      ),
      [`GET ${PATH}/ratings/mine`]: jsonResponse(tasks()),
    })
    renderApp(PATH)

    const panel = await screen.findByRole('region', { name: 'Attendance' })
    expect(await within(panel).findByText('Attendance is final.')).toBeInTheDocument()
    expect(within(panel).getByText('No-show')).toBeInTheDocument()
    expect(within(panel).queryByRole('button')).not.toBeInTheDocument()
  })

  it('pencere kapandıysa sunucunun hatasını gösterir', async () => {
    setup(completed(), {
      [`GET ${PATH}/attendance`]: jsonResponse(attendance()),
      [`PUT ${PATH}/attendance`]: problem(
        409,
        'ATTENDANCE_WINDOW_CLOSED',
        'Attendance can only be marked within 24 hours after the activity ends.',
      ),
      [`GET ${PATH}/ratings/mine`]: jsonResponse(tasks()),
    })
    renderApp(PATH)

    const panel = await screen.findByRole('region', { name: 'Attendance' })
    await userEvent.click((await within(panel).findAllByLabelText('Attended'))[0]!)
    await userEvent.click(within(panel).getByRole('button', { name: 'Save attendance' }))

    expect(await within(panel).findByRole('alert')).toHaveTextContent(/within 24 hours/)
  })

  it('katılımcı yoklama panelini görmez', async () => {
    setup(
      othersListing({
        status: 'completed',
        viewer: { role: 'participant', joinRequestId: 'r1', joinRequestStatus: 'approved' },
      }),
      { [`GET ${PATH}/ratings/mine`]: jsonResponse(tasks()) },
    )
    renderApp(PATH)

    expect(
      await screen.findByRole('region', { name: 'Rate the other attendees' }),
    ).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Attendance' })).not.toBeInTheDocument()
  })
})

describe('Puanlama (US-24)', () => {
  const asParticipant = (extra: Parameters<typeof stubApi>[0]) =>
    setup(
      othersListing({
        status: 'completed',
        viewer: { role: 'participant', joinRequestId: 'r1', joinRequestStatus: 'approved' },
      }),
      extra,
    )

  it('katılımcı diğerlerini 1–5 yıldızla bir kez puanlar', async () => {
    const fetchMock = asParticipant({
      [`GET ${PATH}/ratings/mine`]: jsonResponse(tasks()),
      [`POST ${PATH}/ratings`]: jsonResponse(
        { id: 'r', rateeId: GRACE.id, stars: 4, createdAt: NOW.toISOString() },
        201,
      ),
    })
    renderApp(PATH)

    const panel = await screen.findByRole('region', { name: 'Rate the other attendees' })
    expect(within(panel).getByText(/13 January 2027/)).toBeInTheDocument()
    // Zaten puanlanan kişi için yıldız yok.
    expect(within(panel).queryByRole('group', { name: 'Rate Alan Turing' })).not.toBeInTheDocument()
    expect(within(panel).getByText('✓ Rated')).toBeInTheDocument()

    const send = within(panel).getByRole('button', { name: 'Send rating for Grace Hopper' })
    expect(send).toBeDisabled()
    const stars = within(panel).getByRole('group', { name: 'Rate Grace Hopper' })
    await userEvent.click(within(stars).getByLabelText('4 stars'))
    await userEvent.click(send)

    await waitFor(() => expect(within(panel).getAllByText('✓ Rated')).toHaveLength(2))
    expect(bodiesOf(fetchMock, 'POST', '/ratings')).toEqual([{ rateeId: GRACE.id, stars: 4 }])
  })

  it('organizatör de puanlar', async () => {
    setup(completed(), {
      [`GET ${PATH}/attendance`]: jsonResponse({
        windowClosesAt: ATTENDANCE_CLOSES,
        finalized: true,
        entries: [{ user: GRACE, status: 'attended' }],
      }),
      [`GET ${PATH}/ratings/mine`]: jsonResponse(tasks({ attendees: [{ user: GRACE, ratedByMe: false }] })),
    })
    renderApp(PATH)

    const panel = await screen.findByRole('region', { name: 'Rate the other attendees' })
    expect(within(panel).getByRole('group', { name: 'Rate Grace Hopper' })).toBeInTheDocument()
  })

  it('yoklama kesinleşmeden pencerenin ne zaman açılacağını söyler', async () => {
    vi.setSystemTime(new Date('2027-01-10T15:00:00+03:00'))
    asParticipant({
      [`GET ${PATH}/ratings/mine`]: jsonResponse(tasks({ windowOpen: false, attendees: [] })),
    })
    renderApp(PATH)

    const panel = await screen.findByRole('region', { name: 'Rate the other attendees' })
    expect(within(panel).getByText(/from .*11 January 2027.* until .*13 January 2027/)).toBeInTheDocument()
  })

  it('kapanmış pencereyi bildirir', async () => {
    vi.setSystemTime(new Date('2027-01-14T12:00:00+03:00'))
    asParticipant({
      [`GET ${PATH}/ratings/mine`]: jsonResponse(tasks({ windowOpen: false })),
    })
    renderApp(PATH)

    const panel = await screen.findByRole('region', { name: 'Rate the other attendees' })
    expect(within(panel).getByText(/The rating window closed on/)).toBeInTheDocument()
    expect(within(panel).queryByRole('group')).not.toBeInTheDocument()
  })

  it('sunucu hatasını satırın altında gösterir', async () => {
    asParticipant({
      [`GET ${PATH}/ratings/mine`]: jsonResponse(tasks()),
      [`POST ${PATH}/ratings`]: problem(
        409,
        'RATING_WINDOW_CLOSED',
        'The rating window of this activity has closed.',
      ),
    })
    renderApp(PATH)

    const panel = await screen.findByRole('region', { name: 'Rate the other attendees' })
    await userEvent.click(within(panel).getByLabelText('5 stars'))
    await userEvent.click(within(panel).getByRole('button', { name: 'Send rating for Grace Hopper' }))

    expect(
      await within(panel).findByText('The rating window of this activity has closed.'),
    ).toBeInTheDocument()
  })

  it('katılmayan ziyaretçi puanlama panelini görmez', async () => {
    setup(othersListing({ status: 'completed' }))
    renderApp(PATH)

    await screen.findByRole('heading', { name: 'Belgrad Forest walk' })
    expect(screen.queryByRole('region', { name: 'Rate the other attendees' })).not.toBeInTheDocument()
  })
})

describe('No-show itirazı (US-45)', () => {
  const noShow = (extra: Parameters<typeof stubApi>[0] = {}) =>
    setup(
      othersListing({
        status: 'completed',
        viewer: { role: 'participant', joinRequestId: 'r1', joinRequestStatus: 'approved' },
      }),
      {
        [`GET ${PATH}/ratings/mine`]: problem(
          403,
          'NOT_AN_ATTENDEE',
          'Only people who attended this activity can rate and be rated.',
        ),
        ...extra,
      },
    )

  it('gelmedi işaretlenen katılımcı itiraz eder', async () => {
    const fetchMock = noShow({
      [`POST ${PATH}/no-show-dispute`]: jsonResponse(
        { id: 'd1', listingId: LISTING_ID, status: 'pending', createdAt: NOW.toISOString() },
        201,
      ),
    })
    renderApp(PATH)

    const panel = await screen.findByRole('region', { name: 'You were marked as a no-show' })
    expect(within(panel).getByText(/by .*13 January 2027/)).toBeInTheDocument()

    await userEvent.type(within(panel).getByLabelText('What happened?'), 'Too short')
    await userEvent.click(within(panel).getByRole('button', { name: 'Send dispute' }))
    expect(within(panel).getByRole('alert')).toHaveTextContent('at least 10 characters')

    await userEvent.type(within(panel).getByLabelText('What happened?'), ' — I was there.')
    await userEvent.click(within(panel).getByRole('button', { name: 'Send dispute' }))

    expect(
      await within(panel).findByText(/Your dispute was sent to the moderators/),
    ).toBeInTheDocument()
    expect(bodiesOf(fetchMock, 'POST', '/no-show-dispute')).toEqual([
      { explanation: 'Too short — I was there.' },
    ])
  })

  it('daha önce itiraz edildiyse bunu söyler', async () => {
    noShow({
      [`POST ${PATH}/no-show-dispute`]: problem(
        409,
        'DISPUTE_ALREADY_EXISTS',
        'You have already disputed the no-show marking of this activity.',
      ),
    })
    renderApp(PATH)

    const panel = await screen.findByRole('region', { name: 'You were marked as a no-show' })
    await userEvent.type(within(panel).getByLabelText('What happened?'), 'I was at the meeting point.')
    await userEvent.click(within(panel).getByRole('button', { name: 'Send dispute' }))

    expect(await within(panel).findByText(/You have already disputed/)).toBeInTheDocument()
  })

  it('süre dolduysa formu göstermez', async () => {
    vi.setSystemTime(new Date('2027-01-14T12:00:00+03:00'))
    noShow()
    renderApp(PATH)

    const panel = await screen.findByRole('region', { name: 'You were marked as a no-show' })
    expect(within(panel).getByText(/The time to dispute it ended on/)).toBeInTheDocument()
    expect(within(panel).queryByLabelText('What happened?')).not.toBeInTheDocument()
  })
})
