import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import ReportDialog from '@/components/ReportDialog'
import type { QueueItem } from '@/lib/moderation-api'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

// Kabul senaryoları: tests/features/t15_moderation_panel.feature (US-29, US-30, US-31),
// t07_clubs.feature (US-33), t11_ratings_trust.feature (US-45).

const MODERATOR = { ...USER, isModerator: true }
const MERT = { id: '22222222-2222-4222-8222-222222222222', displayName: 'Mert Participant' }
const LISTING_ID = '55555555-5555-4555-8555-555555555555'
const MESSAGE_ID = '66666666-6666-4666-8666-666666666666'
const CLUB_ID = '77777777-7777-4777-8777-777777777777'
const DISPUTE_ID = '88888888-8888-4888-8888-888888888888'

function caseItem(overrides: Partial<QueueItem>): QueueItem {
  return {
    id: 'case-1',
    kind: 'report',
    status: 'open',
    subject: { type: 'listing', id: LISTING_ID, preview: 'Forest hike\nBring water.' },
    concernedUser: MERT,
    reason: 'spam',
    source: null,
    reportCount: 1,
    reports: [],
    availableActions: ['restore', 'remove', 'suspend', 'ban'],
    decision: null,
    decisionReason: null,
    createdAt: '2026-12-01T09:00:00+03:00',
    ...overrides,
  }
}

const AI_FLAG = caseItem({
  id: 'case-ai',
  kind: 'flagged_content',
  subject: { type: 'listing', id: LISTING_ID, preview: 'Cheap phones\nDM me for prices' },
  reason: 'spam',
  source: 'gemini',
  reportCount: 0,
})
const MESSAGE_REPORT = caseItem({
  id: 'case-msg',
  subject: { type: 'message', id: MESSAGE_ID, preview: 'You are all idiots' },
  reason: 'harassment',
  reportCount: 2,
  reports: [
    {
      id: 'r1',
      reporter: { id: 'veli', displayName: 'Veli Reporter' },
      reason: 'harassment',
      comment: 'Insults everyone on the board.',
      createdAt: '2026-12-02T10:00:00+03:00',
    },
    { id: 'r2', reporter: null, reason: 'spam', comment: null, createdAt: '2026-12-02T11:30:00+03:00' },
  ],
  createdAt: '2026-12-02T10:00:00+03:00',
})
const USER_REPORT = caseItem({
  id: 'case-user',
  subject: { type: 'user', id: MERT.id, preview: MERT.displayName },
  reason: 'unsafe_behaviour',
  availableActions: ['restore', 'suspend', 'ban'],
})
const CLUB_REQUEST = caseItem({
  id: 'case-club',
  kind: 'club_request',
  subject: { type: 'club', id: CLUB_ID, preview: 'ITU Outdoor Club\nHiking every weekend.' },
  reason: 'club_request',
  reportCount: 0,
  availableActions: ['approve', 'reject'],
})
const DISPUTE = caseItem({
  id: 'case-dispute',
  kind: 'no_show_dispute',
  subject: { type: 'no_show', id: DISPUTE_ID, preview: 'Forest hike' },
  reason: 'I was there, the organizer marked me by mistake.',
  reportCount: 0,
  availableActions: ['accept', 'reject'],
})

const queueKey = (status = 'open', page = 1, kind?: string) =>
  `GET /moderation/queue?status=${status}&page=${page}&pageSize=20${kind ? `&kind=${kind}` : ''}`

const pageOf = (items: QueueItem[], totalItems = items.length, page = 1) =>
  jsonResponse({ page, pageSize: 20, totalItems, items })

type Handlers = Parameters<typeof stubApi>[0]

/** Moderatör olarak oturum açar; açık kuyruk `open` dizisinden okunur ve kararla değişebilir. */
function setup(open: QueueItem[], extra: Handlers = {}) {
  startSignedIn()
  const state = { open: [...open] }
  const bodies: { key: string; body: unknown }[] = []
  const record =
    (key: string, respond: () => Response) =>
    (init: RequestInit | undefined): Response => {
      // Yalnızca değişiklik isteklerinin gövdesi kaydedilir.
      if (!key.startsWith('GET ')) {
        bodies.push({ key, body: init?.body ? JSON.parse(String(init.body)) : undefined })
      }
      return respond()
    }
  const fetchMock = stubApi({
    'GET /users/me': jsonResponse(MODERATOR),
    [queueKey()]: () => pageOf(state.open),
    ...Object.fromEntries(
      Object.entries(extra).map(([key, handler]) => [
        key,
        typeof handler === 'function' ? record(key, () => handler(undefined) as Response) : record(key, () => handler.clone()),
      ]),
    ),
  })
  return { state, bodies, fetchMock }
}

async function openQueue() {
  const router = renderApp('/moderation')
  await screen.findByRole('heading', { name: 'Queue' })
  return router
}

const user = () => userEvent.setup()
const cases = () => within(screen.getByRole('list', { name: 'Moderation cases' })).getAllByRole('button')
const pick = async (title: RegExp) => user().click(await screen.findByRole('button', { name: title }))
const writeReason = (text: string) => user().type(screen.getByLabelText('Decision reason'), text)
const detail = () => screen.getByRole('article')

describe('US-30: moderasyon kuyruğu', () => {
  it('US-30-S1: her öğe bir kez, tarihe göre, içerik, neden ve ilgili kullanıcıyla görünür', async () => {
    setup([AI_FLAG, MESSAGE_REPORT, CLUB_REQUEST, DISPUTE])
    await openQueue()
    await screen.findByRole('list', { name: 'Moderation cases' })

    expect(cases().map((item) => item.textContent)).toEqual([
      expect.stringContaining('AI flag · Listing'),
      expect.stringContaining('User report · Message'),
      expect.stringContaining('Club request'),
      expect.stringContaining('No-show dispute'),
    ])

    await pick(/User report · Message/)
    expect(within(detail()).getByText('You are all idiots')).toBeInTheDocument()
    // İlk neden vaka rozetinde, ayrıca ilk şikayette.
    expect(within(detail()).getAllByText('Harassment')).toHaveLength(2)
    expect(within(detail()).getByRole('heading', { name: 'Reports (2)' })).toBeInTheDocument()
    expect(within(detail()).getByRole('link', { name: 'Mert Participant' })).toHaveAttribute(
      'href',
      `/users/${MERT.id}`,
    )
    // Her şikayet: şikayet eden, neden, açıklama ve tarih; silinmiş hesap "Deleted user".
    const reports = within(within(detail()).getByRole('list', { name: 'Reports' })).getAllByRole('listitem')
    expect(reports).toHaveLength(2)
    expect(within(reports[0]!).getByRole('link', { name: 'Veli Reporter' })).toHaveAttribute('href', '/users/veli')
    expect(reports[0]).toHaveTextContent('Harassment')
    expect(reports[0]).toHaveTextContent('Insults everyone on the board.')
    expect(reports[0]).toHaveTextContent('2 Dec 2026, 10:00')
    expect(reports[1]).toHaveTextContent('Deleted user')
    expect(reports[1]).toHaveTextContent('Spam')
    expect(within(reports[1]!).queryByRole('link')).not.toBeInTheDocument()
    expect(detail()).not.toHaveTextContent(/does not send/)

    await pick(/AI flag · Listing/)
    expect(detail()).toHaveTextContent('AI flag: hidden automatically as “Spam” (Gemini).')
    expect(within(detail()).getByText(/Cheap phones/)).toBeInTheDocument()
  })

  it('AI işareti satırı kaynağı gösterir: Gemini, Keyword fallback, Gemini recheck (#112)', async () => {
    const keywordFlag = caseItem({
      id: 'case-kw',
      kind: 'flagged_content',
      subject: { type: 'message', id: MESSAGE_ID, preview: 'Salak olan gelmesin.' },
      reason: 'harassment_or_hate',
      source: 'keyword_fallback',
      reportCount: 0,
    })
    const recheckFlag = caseItem({
      id: 'case-recheck',
      kind: 'flagged_content',
      subject: { type: 'bio', id: MERT.id, preview: 'Suspicious bio' },
      reason: 'sexual',
      source: 'gemini_recheck',
      reportCount: 0,
    })
    const unknownSourceFlag = caseItem({
      id: 'case-legacy',
      kind: 'flagged_content',
      subject: { type: 'listing', id: LISTING_ID, preview: 'Legacy flagged listing' },
      reason: 'dangerous',
      source: null,
      reportCount: 0,
    })
    setup([AI_FLAG, keywordFlag, recheckFlag, unknownSourceFlag])
    await openQueue()

    await pick(/AI flag · Listing.*Spam/)
    expect(detail()).toHaveTextContent('AI flag: hidden automatically as “Spam” (Gemini).')

    await pick(/AI flag · Message/)
    expect(detail()).toHaveTextContent(
      'Keyword flag: hidden automatically as “Harassment or hate” (Keyword fallback).',
    )

    await pick(/AI flag · Profile bio/)
    expect(detail()).toHaveTextContent(
      'AI flag: hidden automatically as “Sexual content” (Gemini recheck).',
    )

    await pick(/AI flag · Listing.*Dangerous/)
    expect(detail()).toHaveTextContent('AI flag: hidden automatically as “Dangerous content”.')
  })

  it('US-30-S2: gizlenen ilanı geri getirir; öğe kuyruktan çıkar', async () => {
    const { state, bodies } = setup([AI_FLAG, MESSAGE_REPORT], {
      'POST /moderation/cases/case-ai/decision': () => {
        state.open = state.open.filter((item) => item.id !== 'case-ai')
        return jsonResponse({ ...AI_FLAG, status: 'resolved', decision: 'restore' })
      },
    })
    await openQueue()

    await pick(/AI flag · Listing/)
    await writeReason('  Not spam, a normal listing.  ')
    await user().click(screen.getByRole('button', { name: 'Restore' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Content restored.')
    expect(bodies).toEqual([
      {
        key: 'POST /moderation/cases/case-ai/decision',
        body: { action: 'restore', reason: 'Not spam, a normal listing.' },
      },
    ])
    await waitFor(() => expect(cases()).toHaveLength(1))
    expect(screen.queryByRole('button', { name: /AI flag · Listing/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('article')).not.toBeInTheDocument()
  })

  it('tür filtresi ve sayfalama isteğe yansır', async () => {
    const many = Array.from({ length: 20 }, (_, index) => caseItem({ id: `c${index}` }))
    startSignedIn()
    // İlk sayfa toplam 25 öğe bildirir; ikinci sayfa ayrı istenir.
    const fetchMock = stubApi({
      'GET /users/me': jsonResponse(MODERATOR),
      [queueKey()]: pageOf(many, 25),
      [queueKey('open', 2)]: pageOf([caseItem({ id: 'last' })], 25, 2),
      [queueKey('open', 1, 'club_request')]: pageOf([CLUB_REQUEST]),
    })
    await openQueue()

    expect(await screen.findByText('Page 1 of 2')).toBeInTheDocument()
    await user().click(screen.getByRole('button', { name: 'Next' }))
    expect(await screen.findByText('Page 2 of 2')).toBeInTheDocument()

    await user().selectOptions(screen.getByLabelText('Type'), 'club_request')
    await waitFor(() => expect(cases()).toHaveLength(1))
    expect(cases()[0]).toHaveTextContent('Club request')
    const urls = fetchMock.mock.calls.map(([url]) => String(url))
    expect(urls.some((url) => url.endsWith('status=open&page=1&pageSize=20&kind=club_request'))).toBe(true)
  })

  it('kuyruk yüklenemezse sunucunun mesajını gösterir', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(MODERATOR),
      [queueKey()]: problem(503, 'SERVICE_UNAVAILABLE', 'The queue is not available right now.'),
    })
    renderApp('/moderation')

    expect(await screen.findByRole('alert')).toHaveTextContent('The queue is not available right now.')
  })
})

describe('US-31: içerik kaldırma, askıya alma ve yasaklama', () => {
  it('US-31-S1: kuralları çiğneyen ilanı kaldırır; yazara gerekçeyle bildirim gider', async () => {
    const { state, bodies } = setup([AI_FLAG], {
      'POST /moderation/cases/case-ai/decision': () => {
        state.open = []
        return jsonResponse({ ...AI_FLAG, status: 'resolved', decision: 'remove' })
      },
    })
    await openQueue()

    await pick(/AI flag · Listing/)
    await writeReason('Advertising is not allowed.')
    await user().click(screen.getByRole('button', { name: 'Remove content' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Content removed. The author was notified.')
    expect(bodies[0]!.body).toEqual({ action: 'remove', reason: 'Advertising is not allowed.' })
    expect(await screen.findByText('Nothing to review.')).toBeInTheDocument()
  })

  it('US-31-S2: kullanıcıyı 7 günlüğüne askıya alır; iptal edilen ilanlar bildirilir', async () => {
    const before = Date.now()
    const { state, bodies } = setup([USER_REPORT], {
      [`PUT /moderation/users/${MERT.id}/suspension`]: () => {
        state.open = []
        return jsonResponse({ userId: MERT.id, status: 'suspended', until: null, cancelledListings: 2 })
      },
    })
    await openQueue()

    await pick(/User report · User/)
    expect(screen.getByLabelText('Suspension length')).toHaveValue('7')
    await writeReason('Repeated harassment.')
    await user().click(screen.getByRole('button', { name: 'Suspend account' }))

    expect(await screen.findByRole('status')).toHaveTextContent(
      'Account suspended for 7 days. 2 upcoming listing(s) cancelled and participants notified.',
    )
    const body = bodies[0]!.body as { type: string; until: string; reason: string }
    expect(body.type).toBe('temporary')
    expect(body.reason).toBe('Repeated harassment.')
    const days = (Date.parse(body.until) - before) / 86_400_000
    expect(days).toBeGreaterThanOrEqual(7)
    expect(days).toBeLessThan(7.01)
  })

  it('ilan şikayetinde askı kararının içerik kararının yerini tutmadığını söyler (UC-19)', async () => {
    setup([MESSAGE_REPORT])
    await openQueue()

    await pick(/User report · Message/)
    expect(detail()).toHaveTextContent('Suspending or banning the author does not close this case')
  })

  it('US-31-S3: kullanıcıyı kalıcı olarak yasaklar', async () => {
    const { state, bodies } = setup([USER_REPORT], {
      [`PUT /moderation/users/${MERT.id}/suspension`]: () => {
        state.open = []
        return jsonResponse({ userId: MERT.id, status: 'banned', until: null, cancelledListings: 0 })
      },
    })
    await openQueue()

    await pick(/User report · User/)
    await writeReason('Threatened other users.')
    await user().click(screen.getByRole('button', { name: 'Ban account' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Account banned.')
    expect(bodies[0]!.body).toEqual({ type: 'permanent', reason: 'Threatened other users.' })
  })

  it('US-31-S4: askıya alınan kullanıcıyı onay adımından sonra geri açar', async () => {
    const resolved = { ...USER_REPORT, status: 'resolved' as const, decision: 'suspend' as const, decisionReason: 'Spam.', availableActions: [] }
    const { bodies } = setup([], {
      [queueKey('resolved')]: pageOf([resolved]),
      [`DELETE /moderation/users/${MERT.id}/suspension`]: new Response(null, { status: 204 }),
    })
    await openQueue()

    await user().selectOptions(screen.getByLabelText('Status'), 'resolved')
    await pick(/User report · User/)
    expect(detail()).toHaveTextContent('Decision: Account suspended')

    await user().click(screen.getByRole('button', { name: 'Reinstate Mert Participant' }))
    expect(bodies).toEqual([]) // onaydan önce istek yok
    expect(detail()).toHaveTextContent('Reinstate Mert Participant? They can sign in again right away.')
    await user().click(screen.getByRole('button', { name: 'Confirm reinstatement' }))

    expect(await screen.findByRole('status')).toHaveTextContent(
      'Mert Participant’s account was reinstated. They can sign in again.',
    )
    expect(document.body).not.toHaveTextContent('There is no list of suspended accounts')
    expect(bodies.map((entry) => entry.key)).toEqual([`DELETE /moderation/users/${MERT.id}/suspension`])
    // Reinstate'in gerekçe alanı yok (backend almıyor).
    expect(screen.queryByLabelText('Decision reason')).not.toBeInTheDocument()
  })
})

describe('karar gerekçesi', () => {
  it('gerekçe zorunludur: boş ya da yalnızca boşluksa istek gönderilmez', async () => {
    const { bodies } = setup([AI_FLAG], {
      'POST /moderation/cases/case-ai/decision': jsonResponse(AI_FLAG),
    })
    await openQueue()

    await pick(/AI flag · Listing/)
    await user().click(screen.getByRole('button', { name: 'Remove content' }))
    expect(detail()).toHaveTextContent('Give a reason for your decision.')
    expect(screen.getByLabelText('Decision reason')).toHaveAttribute('aria-invalid', 'true')

    await writeReason('   ')
    await user().click(screen.getByRole('button', { name: 'Restore' }))
    expect(detail()).toHaveTextContent('Give a reason for your decision.')
    expect(bodies).toEqual([])
  })

  it('gerekçe backend gibi en fazla 500 karakterdir', async () => {
    setup([AI_FLAG])
    await openQueue()

    await pick(/AI flag · Listing/)
    expect(screen.getByLabelText('Decision reason')).toHaveAttribute('maxLength', '500')
    await writeReason('Spam')
    expect(detail()).toHaveTextContent('4/500 characters')
  })

  it('sunucunun alan hatasını (422) gerekçenin altında, diğer hataları uyarı olarak gösterir', async () => {
    let calls = 0
    setup([AI_FLAG], {
      'POST /moderation/cases/case-ai/decision': () => {
        calls += 1
        return calls === 1
          ? problem(422, 'VALIDATION_FAILED', 'Some fields are invalid.', [
              { field: 'reason', code: 'string_too_long', message: 'String should have at most 500 characters' },
            ])
          : problem(409, 'INVALID_REQUEST_STATE', 'This item has already been resolved.')
      },
    })
    await openQueue()

    await pick(/AI flag · Listing/)
    await writeReason('Spam')
    await user().click(screen.getByRole('button', { name: 'Remove content' }))
    expect(await within(detail()).findByText('String should have at most 500 characters')).toBeInTheDocument()

    await user().click(screen.getByRole('button', { name: 'Remove content' }))
    expect(await within(detail()).findByRole('alert')).toHaveTextContent('This item has already been resolved.')
    expect(screen.getByRole('button', { name: /AI flag · Listing/ })).toBeInTheDocument()
  })
})

describe('US-33: kulüp istekleri', () => {
  it('US-33-S1: kulübü onaylar', async () => {
    const { state, bodies } = setup([CLUB_REQUEST], {
      [`POST /moderation/club-requests/${CLUB_ID}/decision`]: () => {
        state.open = []
        return jsonResponse({ id: CLUB_ID, status: 'active' })
      },
    })
    await openQueue()

    await pick(/Club request/)
    expect(detail()).toHaveTextContent('ITU Outdoor Club')
    expect(detail()).toHaveTextContent('Requester: Mert Participant')
    await writeReason('Real student club.')
    await user().click(screen.getByRole('button', { name: 'Approve club' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Club approved. The requester was notified.')
    expect(bodies[0]!.body).toEqual({ decision: 'approve', reason: 'Real student club.' })
  })

  it('US-33-S2: kulüp isteğini gerekçeyle reddeder', async () => {
    const { state, bodies } = setup([CLUB_REQUEST], {
      [`POST /moderation/club-requests/${CLUB_ID}/decision`]: () => {
        state.open = []
        return jsonResponse({ id: CLUB_ID, status: 'rejected' })
      },
    })
    await openQueue()

    await pick(/Club request/)
    await writeReason('Not a university club.')
    await user().click(screen.getByRole('button', { name: 'Reject club' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Club request rejected.')
    expect(bodies[0]!.body).toEqual({ decision: 'reject', reason: 'Not a university club.' })
  })
})

describe('US-45: no-show itirazları', () => {
  it('US-45-S2: itirazı kabul eder; #104 bağımlılığı not olarak görünür', async () => {
    const { state, bodies } = setup([DISPUTE], {
      [`POST /moderation/disputes/${DISPUTE_ID}/decision`]: () => {
        state.open = []
        return jsonResponse({ id: DISPUTE_ID, status: 'accepted' })
      },
    })
    await openQueue()

    await pick(/No-show dispute/)
    expect(detail()).toHaveTextContent('I was there, the organizer marked me by mistake.')
    expect(detail()).toHaveTextContent('#104')
    await writeReason('Other participants confirmed.')
    await user().click(screen.getByRole('button', { name: 'Accept dispute' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Dispute accepted.')
    expect(bodies[0]!.body).toEqual({ decision: 'accept', reason: 'Other participants confirmed.' })
  })

  it('US-45-S3: itirazı reddeder', async () => {
    const { state, bodies } = setup([DISPUTE], {
      [`POST /moderation/disputes/${DISPUTE_ID}/decision`]: () => {
        state.open = []
        return jsonResponse({ id: DISPUTE_ID, status: 'rejected' })
      },
    })
    await openQueue()

    await pick(/No-show dispute/)
    await writeReason('The organizer’s marking is correct.')
    await user().click(screen.getByRole('button', { name: 'Reject dispute' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Dispute rejected.')
    expect(bodies[0]!.body).toEqual({ decision: 'reject', reason: 'The organizer’s marking is correct.' })
  })
})

describe('US-29: şikayetten kuyruğa', () => {
  it('US-29-S1: "harassment" nedeniyle şikayet edilen mesaj kuyrukta bu nedenle görünür', async () => {
    startSignedIn()
    const queue: QueueItem[] = []
    stubApi({
      'GET /users/me': jsonResponse(MODERATOR),
      'POST /reports': (init) => {
        const body = JSON.parse(String(init?.body)) as { targetId: string; reason: string }
        queue.push(caseItem({
          id: 'case-new',
          subject: { type: 'message', id: body.targetId, preview: 'You are all idiots' },
          reason: body.reason,
        }))
        return jsonResponse({ id: 'r1', status: 'open', createdAt: '2026-12-09T10:00:00+03:00' }, 201)
      },
      [queueKey()]: () => pageOf(queue),
    })

    const dialog = render(<ReportDialog targetType="message" targetId={MESSAGE_ID} />)
    await user().click(screen.getByRole('button', { name: 'Report message' }))
    await user().click(screen.getByLabelText('Harassment'))
    await user().click(screen.getByRole('button', { name: 'Send report' }))
    expect(await screen.findByRole('status')).toHaveTextContent('Moderators will review your report.')
    dialog.unmount()

    await openQueue()
    await pick(/User report · Message/)
    expect(within(detail()).getByText('Harassment')).toBeInTheDocument()
  })
})
