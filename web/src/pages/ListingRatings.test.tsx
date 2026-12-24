import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { ListingDetail, UserSummary } from '@/lib/listings-api'
import type { Attendance, RatingTasks } from '@/lib/ratings-api'
import { LISTING_ID, listing, othersListing } from '@/test/listings'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

// US-24, US-39, US-45 (tests/features/t11_ratings_trust.feature): etkinlikten sonra ilan detayı.

const NEW_MEMBER = { score: null, ratingCount: 0, isNewMember: true, oftenCancels: false }

function person(id: string, displayName: string): UserSummary {
  return { id, displayName, photoUrl: null, verifiedStudent: null, trust: NEW_MEMBER }
}

const MERT = person('66666666-6666-4666-8666-666666666666', 'Mert Kaya')
const DENIZ = person('77777777-7777-4777-8777-777777777777', 'Deniz Ak')
const GRACE = othersListing().organizer

const ATTENDANCE: Attendance = {
  windowClosesAt: '2027-01-11T11:30:00+03:00',
  finalized: false,
  entries: [
    { user: MERT, status: 'unmarked' },
    { user: DENIZ, status: 'attended' },
  ],
}

const OPEN_TASKS: RatingTasks = {
  windowOpen: true,
  windowClosesAt: '2027-01-13T11:30:00+03:00',
  attendees: [
    { user: GRACE, ratedByMe: false },
    { user: MERT, ratedByMe: true },
  ],
}

const PATH = `/listings/${LISTING_ID}`
const EMPTY_PAGE = { page: 1, pageSize: 100, totalItems: 0, items: [] }

async function open(current: ListingDetail, extra: Parameters<typeof stubApi>[0] = {}) {
  startSignedIn()
  const fetchMock = stubApi({
    'GET /users/me': jsonResponse(USER),
    [`GET ${PATH}`]: jsonResponse(current),
    // Organizatör paneli istekleri ve katılımcıları ister.
    [`GET ${PATH}/join-requests`]: jsonResponse(EMPTY_PAGE),
    [`GET ${PATH}/participants`]: jsonResponse({ organizer: current.organizer, items: [] }),
    ...extra,
  })
  renderApp(PATH)
  await screen.findByRole('heading', { name: current.title })
  return fetchMock
}

/** `method` ile `path`'e (önek olmadan) giden son isteğin gövdesi. */
function bodyOf(fetchMock: ReturnType<typeof stubApi>, method: string, path: string): unknown {
  const call = [...fetchMock.mock.calls].reverse().find(
    ([url, init]) => (init?.method ?? 'GET') === method && String(url).endsWith(`/api/v1${path}`),
  )
  return call ? JSON.parse(String(call[1]?.body)) : undefined
}

const completedOwn = () => listing({ status: 'completed' })
const completedAsParticipant = () =>
  othersListing({
    status: 'completed',
    viewer: { role: 'participant', joinRequestId: 'jr-1', joinRequestStatus: 'approved' },
  })

describe('Yoklama (US-39)', () => {
  it('organizatör katılımcıları işaretler; yalnızca değişenler gönderilir', async () => {
    const fetchMock = await open(completedOwn(), {
      [`GET ${PATH}/attendance`]: jsonResponse(ATTENDANCE),
      [`GET ${PATH}/ratings/mine`]: jsonResponse({ ...OPEN_TASKS, windowOpen: false, attendees: [] }),
      [`PUT ${PATH}/attendance`]: jsonResponse({
        ...ATTENDANCE,
        entries: [
          { user: MERT, status: 'no_show' },
          { user: DENIZ, status: 'attended' },
        ],
      }),
    })

    const panel = await screen.findByRole('region', { name: 'Attendance' })
    expect(within(panel).getByText(/People you do not mark count as attended/)).toBeInTheDocument()
    const save = within(panel).getByRole('button', { name: 'Save attendance' })
    expect(save).toBeDisabled()

    const mert = within(panel).getByRole('group', { name: 'Attendance of Mert Kaya' })
    await userEvent.click(within(mert).getByRole('button', { name: 'No-show' }))
    // Deniz zaten "attended": yeniden seçmek değişiklik sayılmaz.
    const deniz = within(panel).getByRole('group', { name: 'Attendance of Deniz Ak' })
    await userEvent.click(within(deniz).getByRole('button', { name: 'Attended' }))
    await userEvent.click(save)

    expect(await within(panel).findByText('Attendance saved.')).toBeInTheDocument()
    expect(bodyOf(fetchMock, 'PUT', `${PATH}/attendance`)).toEqual({
      entries: [{ userId: MERT.id, status: 'no_show' }],
    })
    expect(within(mert).getByRole('button', { name: 'No-show' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('kesinleşmiş yoklama yalnızca okunur', async () => {
    await open(completedOwn(), {
      [`GET ${PATH}/attendance`]: jsonResponse({
        ...ATTENDANCE,
        finalized: true,
        entries: [
          { user: MERT, status: 'no_show' },
          { user: DENIZ, status: 'attended' },
        ],
      }),
      [`GET ${PATH}/ratings/mine`]: jsonResponse(OPEN_TASKS),
    })

    const panel = await screen.findByRole('region', { name: 'Attendance' })
    expect(within(panel).getByText('Attendance is final.')).toBeInTheDocument()
    expect(within(panel).getByText('No-show')).toBeInTheDocument()
    expect(within(panel).queryByRole('button', { name: 'Save attendance' })).not.toBeInTheDocument()
  })

  it('pencere kapandıysa hatayı gösterir ve yoklamayı yeniden yükler', async () => {
    let calls = 0
    await open(completedOwn(), {
      [`GET ${PATH}/attendance`]: () => {
        calls += 1
        return Promise.resolve(
          jsonResponse(calls === 1 ? ATTENDANCE : { ...ATTENDANCE, finalized: true }),
        )
      },
      [`GET ${PATH}/ratings/mine`]: jsonResponse(OPEN_TASKS),
      [`PUT ${PATH}/attendance`]: problem(
        409,
        'ATTENDANCE_WINDOW_CLOSED',
        'Attendance can only be marked within 24 hours after the end of the activity.',
      ),
    })

    const panel = await screen.findByRole('region', { name: 'Attendance' })
    const mert = within(panel).getByRole('group', { name: 'Attendance of Mert Kaya' })
    await userEvent.click(within(mert).getByRole('button', { name: 'No-show' }))
    await userEvent.click(within(panel).getByRole('button', { name: 'Save attendance' }))

    expect(await screen.findByText(/within 24 hours after the end/)).toBeInTheDocument()
    expect(await screen.findByText('Attendance is final.')).toBeInTheDocument()
  })

  it('bitmemiş ilanda yoklama ve puanlama yoktur', async () => {
    const fetchMock = await open(listing({ status: 'open' }))

    expect(screen.queryByRole('region', { name: 'Attendance' })).not.toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Ratings' })).not.toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes('/attendance'))).toBe(false)
  })

  it('katılımcı olmayan kullanıcı bitmiş ilanda panel görmez', async () => {
    const fetchMock = await open(othersListing({ status: 'completed' }))

    expect(screen.queryByRole('region', { name: 'Ratings' })).not.toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes('/ratings'))).toBe(false)
  })
})

describe('Puanlama (US-24)', () => {
  it('katılımcı diğerini 1-5 yıldızla puanlar; puanladıkları işaretli', async () => {
    const fetchMock = await open(completedAsParticipant(), {
      [`GET ${PATH}/ratings/mine`]: jsonResponse(OPEN_TASKS),
      [`POST ${PATH}/ratings`]: jsonResponse(
        { id: 'r1', rateeId: GRACE.id, stars: 4, createdAt: '2027-01-12T10:00:00+03:00' },
        201,
      ),
    })

    const panel = await screen.findByRole('region', { name: 'Ratings' })
    expect(within(panel).getByText(/Nobody sees single ratings/)).toBeInTheDocument()
    // Mert zaten puanlandı.
    expect(within(panel).getByText('✓ Rated')).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Attendance' })).not.toBeInTheDocument()

    const rate = within(panel).getByRole('button', { name: `Rate ${GRACE.displayName}` })
    expect(rate).toBeDisabled()
    const stars = within(panel).getByRole('group', { name: `Stars for ${GRACE.displayName}` })
    await userEvent.click(within(stars).getByRole('button', { name: '4 stars' }))
    await userEvent.click(rate)

    const rated = await within(panel).findAllByText('✓ Rated')
    expect(rated).toHaveLength(2)
    // Yalnızca şimdi puanlanan belirerek girer; zaten puanlı olan yerinde durur.
    expect(rated.filter((item) => item.classList.contains('animate-enter'))).toHaveLength(1)
    expect(bodyOf(fetchMock, 'POST', `${PATH}/ratings`)).toEqual({ rateeId: GRACE.id, stars: 4 })
  })

  it('daha önce puanlanmışsa (ALREADY_RATED) puanlandı gösterilir', async () => {
    await open(completedAsParticipant(), {
      [`GET ${PATH}/ratings/mine`]: jsonResponse(OPEN_TASKS),
      [`POST ${PATH}/ratings`]: problem(409, 'ALREADY_RATED', 'Already rated.'),
    })

    const panel = await screen.findByRole('region', { name: 'Ratings' })
    const stars = within(panel).getByRole('group', { name: `Stars for ${GRACE.displayName}` })
    await userEvent.click(within(stars).getByRole('button', { name: '2 stars' }))
    await userEvent.click(within(panel).getByRole('button', { name: `Rate ${GRACE.displayName}` }))

    expect(await within(panel).findAllByText('✓ Rated')).toHaveLength(2)
    expect(within(panel).queryByRole('alert')).not.toBeInTheDocument()
  })

  it('yoklama kesinleşmeden puanlama açılmaz', async () => {
    await open(completedAsParticipant(), {
      [`GET ${PATH}/ratings/mine`]: jsonResponse({ ...OPEN_TASKS, windowOpen: false, attendees: [] }),
    })

    const panel = await screen.findByRole('region', { name: 'Ratings' })
    expect(within(panel).getByText(/Rating opens when attendance is final/)).toBeInTheDocument()
    expect(within(panel).queryByRole('button', { name: /^Rate / })).not.toBeInTheDocument()
  })

  it('pencere kapandıysa bunu söyler', async () => {
    await open(completedAsParticipant(), {
      [`GET ${PATH}/ratings/mine`]: jsonResponse({
        windowOpen: false,
        windowClosesAt: '2026-11-20T11:30:00+03:00',
        attendees: [{ user: GRACE, ratedByMe: false }],
      }),
    })

    const panel = await screen.findByRole('region', { name: 'Ratings' })
    expect(within(panel).getByText(/The rating window closed on/)).toBeInTheDocument()
    expect(within(panel).queryByRole('button', { name: /^Rate / })).not.toBeInTheDocument()
  })

  it('tarayıcı saati ileride olsa bile sunucu windowOpen true dediyse puanlama açık kalır', async () => {
    await open(completedAsParticipant(), {
      [`GET ${PATH}/ratings/mine`]: jsonResponse({
        windowOpen: true,
        windowClosesAt: '2026-11-20T11:30:00+03:00',
        attendees: [{ user: GRACE, ratedByMe: false }],
      }),
    })

    const panel = await screen.findByRole('region', { name: 'Ratings' })
    expect(within(panel).getByRole('button', { name: `Rate ${GRACE.displayName}` })).toBeInTheDocument()
    expect(within(panel).queryByText(/The rating window closed on/)).not.toBeInTheDocument()
  })

  it('gerçekleşmeyen etkinlikte puanlama bölümü yoktur', async () => {
    await open(completedAsParticipant(), {
      [`GET ${PATH}/ratings/mine`]: jsonResponse({
        windowOpen: false,
        windowClosesAt: null,
        attendees: [],
      }),
    })

    await screen.findByText(completedAsParticipant().description)
    expect(screen.queryByRole('region', { name: 'Ratings' })).not.toBeInTheDocument()
  })
})

describe('No-show itirazı (US-45)', () => {
  it('no-show işaretlenen katılımcı itiraz formunu doğrudan görür ve gönderir', async () => {
    const fetchMock = await open(completedAsParticipant(), {
      [`GET ${PATH}/ratings/mine`]: problem(
        403,
        'NOT_AN_ATTENDEE',
        'Only people who attended this activity can rate and be rated.',
      ),
      [`POST ${PATH}/no-show-dispute`]: jsonResponse(
        { id: 'd1', listingId: LISTING_ID, status: 'pending', createdAt: '2027-01-12T10:00:00+03:00' },
        201,
      ),
    })

    const panel = await screen.findByRole('region', { name: 'Ratings' })
    expect(within(panel).getByText(/marked you as a no-show/)).toBeInTheDocument()
    const field = within(panel).getByLabelText('Dispute the no-show marking')

    await userEvent.type(field, 'Too short')
    await userEvent.click(within(panel).getByRole('button', { name: 'Send dispute' }))
    expect(within(panel).getByText('Write between 10 and 500 characters.')).toBeInTheDocument()

    await userEvent.clear(field)
    await userEvent.type(field, '  I was there, we walked together the whole way.  ')
    await userEvent.click(within(panel).getByRole('button', { name: 'Send dispute' }))

    expect(await within(panel).findByText(/sent to the moderators/)).toBeInTheDocument()
    expect(bodyOf(fetchMock, 'POST', `${PATH}/no-show-dispute`)).toEqual({
      explanation: 'I was there, we walked together the whole way.',
    })
  })

  it('yoklama kesinleşmeden de itiraz açılabilir; ikinci itiraz bilgiyle karşılanır', async () => {
    await open(completedAsParticipant(), {
      [`GET ${PATH}/ratings/mine`]: jsonResponse({ ...OPEN_TASKS, windowOpen: false, attendees: [] }),
      [`POST ${PATH}/no-show-dispute`]: problem(
        409,
        'DISPUTE_ALREADY_EXISTS',
        'You have already disputed the no-show marking of this activity.',
      ),
    })

    const panel = await screen.findByRole('region', { name: 'Ratings' })
    await userEvent.click(within(panel).getByRole('button', { name: 'Marked as a no-show by mistake?' }))
    await userEvent.type(
      within(panel).getByLabelText('Dispute the no-show marking'),
      'I arrived ten minutes late but joined.',
    )
    await userEvent.click(within(panel).getByRole('button', { name: 'Send dispute' }))

    expect(await within(panel).findByText(/already disputed/)).toBeInTheDocument()
  })

  it('organizatöre itiraz bağlantısı gösterilmez', async () => {
    await open(completedOwn(), {
      [`GET ${PATH}/attendance`]: jsonResponse(ATTENDANCE),
      [`GET ${PATH}/ratings/mine`]: jsonResponse({ ...OPEN_TASKS, windowOpen: false, attendees: [] }),
    })

    const panel = await screen.findByRole('region', { name: 'Ratings' })
    expect(within(panel).getByText(/Rating opens when attendance is final/)).toBeInTheDocument()
    expect(within(panel).queryByRole('button', { name: /no-show by mistake/ })).not.toBeInTheDocument()
  })
})
