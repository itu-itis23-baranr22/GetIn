import { act, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { JoinRequest } from '@/lib/participation-api'
import { joinRequest, LISTING_ID } from '@/test/listings'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

const MINE = 'GET /users/me/join-requests'
const ids = ['c1', 'c2', 'c3', 'c4'].map((x) => `${x}cccccc-cccc-4ccc-8ccc-cccccccccccc`)
const page = (items: JoinRequest[], totalItems = items.length, n = 1) => ({
  page: n,
  pageSize: 20,
  totalItems,
  items,
})

/** `pages` sırayla döner: her işlemden sonra liste yeniden istenir (son sayfa tekrarlanır). */
async function open(pages: ReturnType<typeof page>[], extra: Parameters<typeof stubApi>[0] = {}) {
  let call = 0
  startSignedIn()
  const fetchMock = stubApi({
    'GET /users/me': jsonResponse(USER),
    [MINE]: () => jsonResponse(pages[Math.min(call++, pages.length - 1)]),
    ...extra,
  })
  const router = renderApp('/my-requests')
  await screen.findByRole('heading', { name: 'My requests' })
  return { fetchMock, router }
}

const item = (title: string) =>
  screen.getByRole('link', { name: title }).closest('li') as HTMLElement

describe('MyRequestsPage', () => {
  it('giriş yapmamış ziyaretçi girişe yönlendirilir', async () => {
    stubApi({})
    renderApp('/my-requests')
    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
  })

  it('istekleri durumlarıyla, sırayı ve teklif süresini göstererek listeler', async () => {
    await open([
      page([
        joinRequest({ id: ids[0], listing: { ...joinRequest().listing, title: 'Pending walk' } }),
        joinRequest({ id: ids[1], status: 'approved', listing: { ...joinRequest().listing, title: 'Going walk' } }),
        joinRequest({ id: ids[2], status: 'waitlisted', waitlistPosition: 2, listing: { ...joinRequest().listing, title: 'Waiting walk' } }),
        joinRequest({
          id: ids[3],
          status: 'offered',
          offer: { offeredAt: '2026-12-08T10:00:00+03:00', expiresAt: '2027-01-08T12:00:00+03:00' },
          listing: { ...joinRequest().listing, title: 'Offered walk' },
        }),
      ]),
    ])

    expect(await screen.findByRole('link', { name: 'Pending walk' })).toHaveAttribute('href', `/listings/${LISTING_ID}`)
    expect(within(item('Pending walk')).getByText('Waiting for approval')).toBeInTheDocument()
    expect(within(item('Going walk')).getByText('Going')).toBeInTheDocument()
    expect(within(item('Waiting walk')).getByText(/#2 on the waitlist/)).toBeInTheDocument()
    expect(within(item('Offered walk')).getByText(/Confirm before Fri, 8 January 2027.*12:00/)).toBeInTheDocument()
  })

  it('varsayılan olarak yaklaşanları ister; "All" geçmişleri de getirir', async () => {
    const { fetchMock } = await open([page([])])
    expect(await screen.findByText(/You have no upcoming requests\./)).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'All' }))
    await screen.findByText(/You have not sent any requests yet\./)

    const urls = fetchMock.mock.calls.map(([url]) => String(url)).filter((u) => u.includes('/users/me/join-requests'))
    expect(urls[0]).toContain('upcomingOnly=true')
    expect(urls.at(-1)).toContain('upcomingOnly=false')
  })

  it('US-21-S6: bekleyen isteği geri çeker ve listeyi yeniler', async () => {
    const { fetchMock } = await open([page([joinRequest({ id: ids[0] })]), page([joinRequest({ id: ids[0], status: 'withdrawn' })])], {
      [`POST /join-requests/${ids[0]}/withdraw`]: jsonResponse({ joinRequest: joinRequest({ status: 'withdrawn' }), lastMinuteCancellation: false }),
    })

    await userEvent.click(await screen.findByRole('button', { name: 'Withdraw request' }))

    expect(await screen.findByText('Your request was withdrawn.')).toBeInTheDocument()
    expect(await screen.findByText('Withdrawn')).toBeInTheDocument()
    expect(fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(1)
  })

  it('US-20-S2: teklifi kabul eder', async () => {
    const offered = joinRequest({
      id: ids[0],
      status: 'offered',
      offer: { offeredAt: '2026-12-08T10:00:00+03:00', expiresAt: '2027-01-08T12:00:00+03:00' },
    })
    await open([page([offered]), page([{ ...offered, status: 'approved', offer: null }])], {
      [`POST /join-requests/${ids[0]}/offer/accept`]: jsonResponse({ ...offered, status: 'approved' }),
    })

    await userEvent.click(await screen.findByRole('button', { name: "I'm joining" }))

    expect(await screen.findByText(/You're in!/)).toBeInTheDocument()
    expect(await screen.findByText('Going')).toBeInTheDocument()
  })

  it('US-20-S4: teklifi reddeder', async () => {
    const offered = joinRequest({ id: ids[0], status: 'offered', offer: { offeredAt: '2026-12-08T10:00:00+03:00', expiresAt: '2027-01-08T12:00:00+03:00' } })
    await open([page([offered]), page([{ ...offered, status: 'withdrawn', offer: null }])], {
      [`POST /join-requests/${ids[0]}/offer/decline`]: jsonResponse({ ...offered, status: 'withdrawn' }),
    })

    await userEvent.click(await screen.findByRole('button', { name: "I can't come" }))

    expect(await screen.findByText('You declined the place. No cancellation is recorded.')).toBeInTheDocument()
  })

  it('süresi dolmuş teklifte (409) nedenini söyler ve listeyi yeniler', async () => {
    const offered = joinRequest({ id: ids[0], status: 'offered', offer: { offeredAt: '2026-12-08T10:00:00+03:00', expiresAt: '2027-01-08T12:00:00+03:00' } })
    await open([page([offered]), page([{ ...offered, status: 'expired', offer: null }])], {
      [`POST /join-requests/${ids[0]}/offer/accept`]: problem(409, 'OFFER_EXPIRED', 'The deadline of this offer passed.'),
    })

    await userEvent.click(await screen.findByRole('button', { name: "I'm joining" }))

    expect(await screen.findByText('The deadline of this offer passed.')).toBeInTheDocument()
    expect(await screen.findByText('Expired')).toBeInTheDocument()
  })

  it('US-21-S1 / S2: ayrılmadan önce onay ister, 24 saatten az kala uyarır', async () => {
    const soon = new Date(Date.now() + 3 * 60 * 60 * 1000).toISOString()
    const going = joinRequest({ id: ids[0], status: 'approved', listing: { ...joinRequest().listing, startTime: soon } })
    const { fetchMock } = await open([page([going]), page([{ ...going, status: 'withdrawn' }])], {
      [`POST /join-requests/${ids[0]}/withdraw`]: jsonResponse({ joinRequest: { ...going, status: 'withdrawn' }, lastMinuteCancellation: true }),
    })

    await userEvent.click(await screen.findByRole('button', { name: 'Leave Belgrad Forest walk' }))
    expect(screen.getByText(/lowers your trust score/)).toBeInTheDocument()
    expect(fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(0)
    await userEvent.click(screen.getByRole('button', { name: 'Yes, leave' }))

    expect(await screen.findByText('You left the activity. This was recorded as a last-minute cancellation.')).toBeInTheDocument()
  })

  it('kapanmış ilanlarda işlem düğmesi yoktur', async () => {
    await open([page([joinRequest({ id: ids[0], listing: { ...joinRequest().listing, status: 'started' } })])])
    await screen.findByText('Waiting for approval')
    expect(screen.queryByRole('button', { name: 'Withdraw request' })).not.toBeInTheDocument()
  })

  it('işlem sürerken düğmeler kilitlidir', async () => {
    let answer!: (response: Response) => void
    const { fetchMock } = await open([page([joinRequest({ id: ids[0] }), joinRequest({ id: ids[1], status: 'waitlisted' })])], {
      [`POST /join-requests/${ids[0]}/withdraw`]: () => new Promise<Response>((resolve) => (answer = resolve)),
    })

    await userEvent.click(await screen.findByRole('button', { name: 'Withdraw request' }))
    expect(screen.getByRole('button', { name: 'Leave the waitlist' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Withdraw request' }))
    await act(async () => answer(jsonResponse({ joinRequest: joinRequest({ status: 'withdrawn' }), lastMinuteCancellation: false })))

    expect(fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(1)
  })

  it('sayfalama: 20’den fazla istekte sonraki sayfayı ister', async () => {
    const many = Array.from({ length: 20 }, (_, i) => joinRequest({ id: `${i}`.padStart(8, '0') + '-dddd-4ddd-8ddd-dddddddddddd' }))
    const { fetchMock } = await open([page(many, 25), page(many.slice(0, 5), 25, 2)])

    expect(await screen.findByText('Page 1 of 2')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Next' }))

    expect(await screen.findByText('Page 2 of 2')).toBeInTheDocument()
    expect(String(fetchMock.mock.calls.at(-1)![0])).toContain('page=2')
  })

  it('filtre değişince eski isteğin geç gelen yanıtı yeni listeyi ezmez', async () => {
    let answerUpcoming!: (response: Response) => void
    let calls = 0
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      // 1. istek (Upcoming) bekletilir; 2. istek (All) hemen döner.
      [MINE]: () => {
        calls += 1
        return calls > 1
          ? jsonResponse(page([joinRequest({ id: ids[1], status: 'withdrawn', listing: { ...joinRequest().listing, title: 'Old one' } })]))
          : new Promise<Response>((resolve) => (answerUpcoming = resolve))
      },
    })
    renderApp('/my-requests')
    await userEvent.click(await screen.findByRole('button', { name: 'All' }))
    expect(await screen.findByRole('link', { name: 'Old one' })).toBeInTheDocument()

    await act(async () => answerUpcoming(jsonResponse(page([joinRequest({ listing: { ...joinRequest().listing, title: 'Stale' } })]))))

    expect(screen.queryByRole('link', { name: 'Stale' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Old one' })).toBeInTheDocument()
  })

  it('liste alınamazsa hata gösterir', async () => {
    startSignedIn()
    stubApi({ 'GET /users/me': jsonResponse(USER), [MINE]: problem(500, 'INTERNAL_ERROR', 'Something broke.') })
    renderApp('/my-requests')
    expect(await screen.findByText('Something broke.')).toBeInTheDocument()
  })

  it('otomatik moderasyon çıkarmasını organizatör çıkarmasından ayırır', async () => {
    await open([
      page([
        joinRequest({
          id: ids[0],
          status: 'removed',
          removalReason: 'Removed automatically after repeated flagged messages.',
          listing: { ...joinRequest().listing, title: 'Flagged hike' },
        }),
        joinRequest({
          id: ids[1],
          status: 'removed',
          removalReason: null,
          listing: { ...joinRequest().listing, title: 'Organizer hike' },
        }),
      ]),
    ])

    await screen.findByRole('link', { name: 'Flagged hike' })
    expect(within(item('Flagged hike')).getByText('Removed for flagged messages')).toBeInTheDocument()
    expect(
      within(item('Flagged hike')).getByText(/Removed after repeated flagged messages\./),
    ).toBeInTheDocument()
    expect(
      within(item('Flagged hike')).queryByText('Removed by the organizer'),
    ).not.toBeInTheDocument()

    expect(within(item('Organizer hike')).getByText('Removed by the organizer')).toBeInTheDocument()
  })
})
