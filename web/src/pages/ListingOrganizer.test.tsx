import { act, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { JoinRequest, Participant } from '@/lib/participation-api'
import { joinRequest, LISTING_ID, listing } from '@/test/listings'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

const BOB = {
  id: '77777777-7777-4777-8777-777777777777',
  displayName: 'Bob Builder',
  photoUrl: null,
  verifiedStudent: null,
  trust: USER.trust,
}
const CAROL = { ...BOB, id: '88888888-8888-4888-8888-888888888888', displayName: 'Carol Shaw' }
const BOB_REQ = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
const CAROL_REQ = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'

const pendingBob = joinRequest({ id: BOB_REQ, applicant: BOB, message: 'first longer hike for me' })
const page = (items: JoinRequest[]) => ({ page: 1, pageSize: 100, totalItems: items.length, items })
const participant = (user: typeof BOB, id: string, promoted = false): Participant => ({
  user,
  joinRequestId: id,
  approvedAt: '2026-12-06T10:00:00+03:00',
  promotedFromWaitlist: promoted,
})

/**
 * Ada kendi ilanını açar. `states` sırayla döner: her işlemden sonra panel istekleri ve katılımcıları
 * yeniden ister, bir sonraki durum gelir (son durum tekrarlanır).
 */
async function open(
  states: { requests: JoinRequest[]; participants: Participant[] }[],
  extra: Parameters<typeof stubApi>[0] = {},
  current = listing(),
) {
  let r = 0
  let p = 0
  startSignedIn()
  const fetchMock = stubApi({
    'GET /users/me': jsonResponse(USER),
    [`GET /listings/${LISTING_ID}`]: jsonResponse(current),
    [`GET /listings/${LISTING_ID}/join-requests`]: () =>
      jsonResponse(page(states[Math.min(r++, states.length - 1)].requests)),
    [`GET /listings/${LISTING_ID}/participants`]: () =>
      jsonResponse({
        organizer: current.organizer,
        items: states[Math.min(p++, states.length - 1)].participants,
      }),
    ...extra,
  })
  renderApp(`/listings/${LISTING_ID}`)
  await screen.findByRole('heading', { name: 'Belgrad Forest walk' })
  await screen.findByRole('heading', { name: /Participants \(/ })
  return fetchMock
}

const panel = () => screen.getByRole('region', { name: 'Participants and requests' })
const posts = (fetchMock: ReturnType<typeof stubApi>, suffix: string) =>
  fetchMock.mock.calls.filter(([url, init]) => init?.method === 'POST' && String(url).endsWith(suffix))

describe('ilan detayında organizatör paneli (US-19)', () => {
  it('bekleyen isteği mesajıyla gösterir ve yalnızca aktif istekleri ister', async () => {
    const fetchMock = await open([{ requests: [pendingBob], participants: [] }])

    expect(within(panel()).getByRole('link', { name: 'Bob Builder' })).toHaveAttribute('href', `/users/${BOB.id}`)
    expect(within(panel()).getByText('“first longer hike for me”')).toBeInTheDocument()
    const url = String(fetchMock.mock.calls.find(([u]) => String(u).includes('/join-requests'))![0])
    expect(url).toContain('status=pending&status=waitlisted&status=offered')
    expect(screen.queryByRole('region', { name: 'Participation' })).not.toBeInTheDocument()
  })

  it('US-42: sık iptal edenlerin isteğinde, bekleme listesinde ve katılımcılarda uyarı rozeti vardır', async () => {
    const often = (user: typeof BOB) => ({ ...user, trust: { ...user.trust, oftenCancels: true } })
    const DAN = { ...BOB, id: '99999999-9999-4999-8999-999999999999', displayName: 'Dan Brown' }
    await open([
      {
        requests: [
          joinRequest({ id: 'r1', applicant: often(BOB) }),
          joinRequest({ id: 'r2', applicant: CAROL }),
          joinRequest({ id: 'r3', applicant: often(CAROL), status: 'waitlisted', waitlistPosition: 1 }),
        ],
        participants: [participant(often(DAN), 'r4')],
      },
    ])

    const rows = within(panel()).getAllByRole('listitem')
    expect(rows).toHaveLength(4)
    expect(rows[0]).toHaveTextContent('Bob BuilderOften cancels')
    expect(rows[1]).toHaveTextContent('Carol Shaw')
    expect(rows[1]).not.toHaveTextContent('Often cancels')
    expect(rows[2]).toHaveTextContent('Carol ShawOften cancels')
    expect(rows[3]).toHaveTextContent('Dan BrownOften cancels')
  })

  it('US-19-S1: isteği onaylar; kişi katılımcılara geçer', async () => {
    const fetchMock = await open(
      [
        { requests: [pendingBob], participants: [] },
        { requests: [], participants: [participant(BOB, BOB_REQ)] },
      ],
      { [`POST /join-requests/${BOB_REQ}/approve`]: jsonResponse(joinRequest({ id: BOB_REQ, status: 'approved' })) },
    )

    await userEvent.click(screen.getByRole('button', { name: 'Approve Bob Builder' }))

    expect(await screen.findByText('Bob Builder is approved.')).toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: 'Participants (1 of 8)' })).toBeInTheDocument()
    expect(within(panel()).getByText('No pending requests.')).toBeInTheDocument()
    expect(posts(fetchMock, '/approve')).toHaveLength(1)
  })

  it('US-19-S2: isteği reddeder', async () => {
    const fetchMock = await open(
      [{ requests: [pendingBob], participants: [] }, { requests: [], participants: [] }],
      { [`POST /join-requests/${BOB_REQ}/reject`]: jsonResponse(joinRequest({ id: BOB_REQ, status: 'rejected' })) },
    )

    await userEvent.click(screen.getByRole('button', { name: 'Decline Bob Builder' }))

    expect(await screen.findByText("Bob Builder's request was declined.")).toBeInTheDocument()
    expect(JSON.parse(posts(fetchMock, '/reject')[0][1]!.body as string)).toEqual({ reason: null })
  })

  it('US-19-S3: yer kalmadıysa onay reddedilir ve kişi bekleme listesine alınır', async () => {
    await open(
      [
        { requests: [pendingBob], participants: [] },
        { requests: [{ ...pendingBob, status: 'waitlisted', waitlistPosition: 1 }], participants: [] },
      ],
      {
        [`POST /join-requests/${BOB_REQ}/approve`]: problem(
          409,
          'LISTING_FULL',
          'There are no free places. The request has been moved to the waitlist.',
        ),
      },
    )

    await userEvent.click(screen.getByRole('button', { name: 'Approve Bob Builder' }))

    expect(await screen.findByText(/moved to the waitlist/)).toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: 'Waitlist' })).toBeInTheDocument()
    expect(within(panel()).getByText('#1')).toBeInTheDocument()
  })

  it('bekleme listesini sırasıyla ve teklif süresiyle gösterir', async () => {
    await open([
      {
        requests: [
          { ...pendingBob, status: 'offered', waitlistPosition: null, offer: { offeredAt: '2026-12-08T10:00:00+03:00', expiresAt: '2027-01-08T12:00:00+03:00' } },
          joinRequest({ id: CAROL_REQ, applicant: CAROL, status: 'waitlisted', waitlistPosition: 1 }),
        ],
        participants: [],
      },
    ])

    expect(within(panel()).getByText(/place offered until Fri, 8 January 2027.*12:00/)).toBeInTheDocument()
    expect(within(panel()).getByText('#1')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Decline Carol Shaw' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Decline Bob Builder' })).not.toBeInTheDocument()
  })

  it('US-19-S5: katılımcıyı onay sorarak çıkarır', async () => {
    const fetchMock = await open(
      [
        { requests: [], participants: [participant(BOB, BOB_REQ), participant(CAROL, CAROL_REQ, true)] },
        { requests: [], participants: [participant(CAROL, CAROL_REQ, true)] },
      ],
      { [`POST /join-requests/${BOB_REQ}/remove`]: jsonResponse(joinRequest({ id: BOB_REQ, status: 'removed' })) },
    )
    expect(within(panel()).getByText('· from the waitlist')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Remove Bob Builder' }))
    expect(screen.getByText(/Remove Bob Builder\? They will be notified/)).toBeInTheDocument()
    expect(posts(fetchMock, '/remove')).toHaveLength(0)
    await userEvent.click(screen.getByRole('button', { name: 'Yes, remove' }))

    expect(await screen.findByText('Bob Builder was removed.')).toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: 'Participants (1 of 8)' })).toBeInTheDocument()
    expect(posts(fetchMock, '/remove')).toHaveLength(1)
  })

  it('çıkarmadan vazgeçilebilir', async () => {
    await open([{ requests: [], participants: [participant(BOB, BOB_REQ)] }])
    await userEvent.click(screen.getByRole('button', { name: 'Remove Bob Builder' }))
    await userEvent.click(screen.getByRole('button', { name: 'Keep' }))
    expect(screen.getByRole('button', { name: 'Remove Bob Builder' })).toBeInTheDocument()
  })

  it('işlem sürerken diğer düğmeler kilitlidir; ikinci tıklama istek göndermez', async () => {
    let answer!: (response: Response) => void
    const fetchMock = await open(
      [{ requests: [pendingBob, joinRequest({ id: CAROL_REQ, applicant: CAROL })], participants: [] }],
      { [`POST /join-requests/${BOB_REQ}/approve`]: () => new Promise<Response>((resolve) => (answer = resolve)) },
    )

    await userEvent.click(screen.getByRole('button', { name: 'Approve Bob Builder' }))
    expect(screen.getByRole('button', { name: 'Approve Bob Builder' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Approve Carol Shaw' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Approve Bob Builder' }))
    await act(async () => answer(jsonResponse(joinRequest({ id: BOB_REQ, status: 'approved' }))))

    expect(posts(fetchMock, '/approve')).toHaveLength(1)
  })

  it('işlem hatasında mesajı gösterir, panel yerinde kalır', async () => {
    await open([{ requests: [pendingBob], participants: [] }], {
      [`POST /join-requests/${BOB_REQ}/approve`]: problem(500, 'INTERNAL_ERROR', 'Something broke.'),
    })

    await userEvent.click(screen.getByRole('button', { name: 'Approve Bob Builder' }))

    expect(await within(panel()).findByRole('alert')).toHaveTextContent('Something broke.')
    expect(screen.getByRole('button', { name: 'Approve Bob Builder' })).toBeEnabled()
  })

  it('istekler alınamazsa hata gösterir', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [`GET /listings/${LISTING_ID}`]: jsonResponse(listing()),
      [`GET /listings/${LISTING_ID}/join-requests`]: problem(500, 'INTERNAL_ERROR', 'Requests are unavailable.'),
      [`GET /listings/${LISTING_ID}/participants`]: jsonResponse({ organizer: listing().organizer, items: [] }),
    })
    renderApp(`/listings/${LISTING_ID}`)

    expect(await screen.findByText('Requests are unavailable.')).toBeInTheDocument()
  })

  it('başlamış etkinlikte işlem düğmeleri yoktur', async () => {
    await open(
      [{ requests: [pendingBob], participants: [participant(CAROL, CAROL_REQ)] }],
      {},
      listing({ status: 'started' }),
    )

    expect(screen.queryByRole('button', { name: 'Approve Bob Builder' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Remove Carol Shaw' })).not.toBeInTheDocument()
  })
})
