import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { saveSession } from '@/lib/auth-storage'
import type { ListingDetail } from '@/lib/listings-api'
import {
  joinRequest,
  LISTING_ID,
  othersListing,
  REQUEST_ID,
  viewerWith,
} from '@/test/listings'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, TOKEN_RESPONSE, USER } from '@/test/utils'

const LISTING = `GET /listings/${LISTING_ID}`
const JOIN = `POST /listings/${LISTING_ID}/join-requests`
const WITHDRAW = `POST /join-requests/${REQUEST_ID}/withdraw`

/**
 * Giriş yapmış Ada başkasının ilanını açar. `views` sırayla döndürülür: işlemden sonra ilan
 * yeniden istendiğinde bir sonraki görünüm gelir (son görünüm tekrarlanır).
 */
async function open(views: ListingDetail[], extra: Parameters<typeof stubApi>[0] = {}) {
  let call = 0
  startSignedIn()
  const fetchMock = stubApi({
    'GET /users/me': jsonResponse(USER),
    [LISTING]: () => jsonResponse(views[Math.min(call++, views.length - 1)]),
    ...extra,
  })
  const router = renderApp(`/listings/${LISTING_ID}`)
  await screen.findByRole('heading', { name: 'Belgrad Forest walk' })
  return { fetchMock, router }
}

const panel = () => screen.getByRole('region', { name: 'Participation' })

function bodies(fetchMock: ReturnType<typeof stubApi>, key: string) {
  const [method, path] = key.split(' ')
  return fetchMock.mock.calls
    .filter(([url, init]) => (init?.method ?? 'GET') === method && String(url).endsWith(path))
    .map(([, init]) => (init?.body ? JSON.parse(init.body as string) : undefined))
}

describe('ilan detayında katılım (katılımcı tarafı)', () => {
  it('ziyaretçi giriş yapmaya yönlendirilir, girişten sonra ilana döner', async () => {
    stubApi({
      [LISTING]: jsonResponse(othersListing()),
      'POST /auth/login': jsonResponse(TOKEN_RESPONSE),
    })
    const router = renderApp(`/listings/${LISTING_ID}`)

    await userEvent.click(await screen.findByRole('link', { name: 'Sign in to join' }))
    await userEvent.type(await screen.findByLabelText('Email'), 'ada@example.com')
    await userEvent.type(screen.getByLabelText('Password'), 'correct-horse')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('button', { name: 'Request to join' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe(`/listings/${LISTING_ID}`)
  })

  it('US-18-S1 / US-36-S4: onay gereken ilana mesajla istek gönderir, istek beklemede görünür', async () => {
    const { fetchMock } = await open([othersListing(), viewerWith('applicant', 'pending')], {
      [JOIN]: jsonResponse(joinRequest({ message: 'first longer hike for me' }), 201),
    })

    await userEvent.type(within(panel()).getByLabelText(/Message to the organizer/), 'first longer hike for me')
    await userEvent.click(screen.getByRole('button', { name: 'Request to join' }))

    expect(await screen.findByText('Request sent. The organizer will approve or decline it.')).toBeInTheDocument()
    expect(await screen.findByText('Your request is waiting for the organizer’s decision.')).toBeInTheDocument()
    expect(bodies(fetchMock, JOIN)).toEqual([{ message: 'first longer hike for me' }])
  })

  it('mesaj boşsa null gönderilir', async () => {
    const { fetchMock } = await open([othersListing(), viewerWith('applicant', 'pending')], {
      [JOIN]: jsonResponse(joinRequest(), 201),
    })

    await userEvent.click(screen.getByRole('button', { name: 'Request to join' }))

    await screen.findByText('Your request is waiting for the organizer’s decision.')
    expect(bodies(fetchMock, JOIN)).toEqual([{ message: null }])
  })

  it('US-36-S2: açık ilanda istek hemen onaylanır ve tam buluşma noktası yeniden yüklemeyle görünür', async () => {
    await open([othersListing({ joinMode: 'open' }), viewerWith('participant', 'approved', { joinMode: 'open' })], {
      [JOIN]: jsonResponse(joinRequest({ status: 'approved' }), 201),
    })
    expect(screen.queryByText('Neşet Suyu entrance')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Join' }))

    expect(await screen.findByText(/You're in!/)).toBeInTheDocument()
    expect(await screen.findByText('Neşet Suyu entrance')).toBeInTheDocument()
    expect(screen.getByText('✓ You are going to this activity.')).toBeInTheDocument()
  })

  it('US-36-S3 / US-20-S1: dolu ilanda bekleme listesine alınır ve sırası görünür', async () => {
    const full = { waitlistOnly: true, placesLeft: 0, status: 'full' as const }
    const waiting = joinRequest({ status: 'waitlisted', waitlistPosition: 3 })
    await open([othersListing(full), viewerWith('applicant', 'waitlisted', full)], {
      [JOIN]: jsonResponse(waiting, 201),
      'GET /users/me/join-requests': jsonResponse({ page: 1, pageSize: 100, totalItems: 1, items: [waiting] }),
    })

    await userEvent.click(screen.getByRole('button', { name: 'Join the waitlist' }))

    expect(await screen.findByText('The activity is full. You are #3 on the waitlist.')).toBeInTheDocument()
    expect(await screen.findByText('You are #3 on the waitlist.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Leave the waitlist' })).toBeInTheDocument()
  })

  it('US-18-S2: tekrar istekte mevcut durum gösterilir', async () => {
    await open([othersListing(), viewerWith('applicant', 'pending')], {
      [JOIN]: problem(409, 'ALREADY_REQUESTED', 'You have already sent a request to this activity (status: pending).'),
    })

    await userEvent.click(screen.getByRole('button', { name: 'Request to join' }))

    expect(await screen.findByText(/already sent a request/)).toBeInTheDocument()
    expect(await screen.findByText('Your request is waiting for the organizer’s decision.')).toBeInTheDocument()
  })

  it('US-18-S3: başlamış etkinliğe istek gönderilemez; kendi ilanında katılım paneli yoktur', async () => {
    await open([othersListing({ status: 'started' })])
    expect(screen.queryByRole('region', { name: 'Participation' })).not.toBeInTheDocument()
  })

  it('US-18-S6: reddedilen kullanıcı yeniden istek gönderemez', async () => {
    await open([viewerWith('none', 'rejected')])

    expect(within(panel()).getByText('The organizer declined your request for this activity.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Request to join' })).not.toBeInTheDocument()
  })

  it('çıkarılan kullanıcı da yeniden istek gönderemez', async () => {
    await open([viewerWith('none', 'removed')])
    expect(within(panel()).getByText('The organizer removed you from this activity.')).toBeInTheDocument()
  })

  it('işaretlenen mesajlar yüzünden çıkarılan kullanıcıya moderasyon nedeni gösterilir', async () => {
    await open([
      othersListing({
        viewer: {
          role: 'none',
          joinRequestId: REQUEST_ID,
          joinRequestStatus: 'removed',
          removalReason: 'Removed after repeated flagged messages.',
        },
      }),
    ])
    expect(
      within(panel()).getByText(
        'You were removed from this activity after repeated flagged messages.',
      ),
    ).toBeInTheDocument()
    expect(
      within(panel()).queryByText('The organizer removed you from this activity.'),
    ).not.toBeInTheDocument()
  })

  it('geri çekilmiş ya da süresi dolmuş istekten sonra yeniden istenebilir', async () => {
    await open([viewerWith('none', 'expired')])
    expect(within(panel()).getByText('Your earlier request or offer expired.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Request to join' })).toBeInTheDocument()
  })

  it('300 karakterden uzun mesajı göndermez; sunucunun alan hatasını gösterir', async () => {
    const { fetchMock } = await open([othersListing()], {
      [JOIN]: problem(422, 'VALIDATION_FAILED', 'Check the fields.', [
        { field: 'message', code: 'too_long', message: 'Message is too long.' },
      ]),
    })

    await userEvent.click(within(panel()).getByLabelText(/Message to the organizer/))
    await userEvent.paste('x'.repeat(301))
    await userEvent.click(screen.getByRole('button', { name: 'Request to join' }))
    expect(screen.getByText('Message must be at most 300 characters.')).toBeInTheDocument()
    expect(bodies(fetchMock, JOIN)).toEqual([])

    await userEvent.clear(within(panel()).getByLabelText(/Message to the organizer/))
    await userEvent.type(within(panel()).getByLabelText(/Message to the organizer/), 'hi')
    await userEvent.click(screen.getByRole('button', { name: 'Request to join' }))
    expect(await screen.findByText('Message is too long.')).toBeInTheDocument()
  })

  it('istek sürerken düğme kilitlidir, ikinci tıklama yeni istek göndermez', async () => {
    let answer!: (response: Response) => void
    const { fetchMock } = await open([othersListing(), viewerWith('applicant', 'pending')], {
      [JOIN]: () => new Promise<Response>((resolve) => (answer = resolve)),
    })

    await userEvent.click(screen.getByRole('button', { name: 'Request to join' }))
    expect(screen.getByRole('button', { name: 'Sending…' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Sending…' }))
    await act(async () => answer(jsonResponse(joinRequest(), 201)))

    await screen.findByText('Your request is waiting for the organizer’s decision.')
    expect(bodies(fetchMock, JOIN)).toHaveLength(1)
  })

  it('sunucu hatasında mesajı gösterir ve form yerinde kalır', async () => {
    await open([othersListing()], { [JOIN]: problem(500, 'INTERNAL_ERROR', 'Something broke.') })

    await userEvent.click(screen.getByRole('button', { name: 'Request to join' }))

    expect(await within(panel()).findByRole('alert')).toHaveTextContent('Something broke.')
    expect(screen.getByRole('button', { name: 'Request to join' })).toBeEnabled()
  })

  it('US-21-S6: bekleyen isteği geri çeker', async () => {
    const { fetchMock } = await open([viewerWith('applicant', 'pending'), viewerWith('none', 'withdrawn')], {
      [WITHDRAW]: jsonResponse({ joinRequest: joinRequest({ status: 'withdrawn' }), lastMinuteCancellation: false }),
    })

    await userEvent.click(screen.getByRole('button', { name: 'Withdraw request' }))

    expect(await screen.findByText('Your request was withdrawn.')).toBeInTheDocument()
    expect(await screen.findByRole('button', { name: 'Request to join' })).toBeInTheDocument()
    expect(bodies(fetchMock, WITHDRAW)).toHaveLength(1)
  })

  it('onaylı katılımcı tam buluşma noktasını görür', async () => {
    await open([viewerWith('participant', 'approved')])
    expect(screen.getByText('Neşet Suyu entrance')).toBeInTheDocument()
    expect(within(panel()).getByText('✓ You are going to this activity.')).toBeInTheDocument()
  })

  it('US-21-S1: ayrılmadan önce onay ister, ayrılınca tam adres kaybolur', async () => {
    const { fetchMock } = await open([viewerWith('participant', 'approved'), othersListing()], {
      [WITHDRAW]: jsonResponse({ joinRequest: joinRequest({ status: 'withdrawn' }), lastMinuteCancellation: false }),
    })

    await userEvent.click(screen.getByRole('button', { name: 'Leave activity' }))
    expect(screen.getByText(/Leave this activity\?/)).toBeInTheDocument()
    expect(screen.queryByText(/last-minute cancellation/)).not.toBeInTheDocument()
    expect(bodies(fetchMock, WITHDRAW)).toHaveLength(0)

    await userEvent.click(screen.getByRole('button', { name: 'Yes, leave' }))

    expect(await screen.findByText('You left the activity.')).toBeInTheDocument()
    expect(await screen.findByRole('button', { name: 'Request to join' })).toBeInTheDocument()
    expect(screen.queryByText('Neşet Suyu entrance')).not.toBeInTheDocument()
  })

  it('US-21-S2: 24 saatten az kala ayrılırken uyarır; sunucu son dakika iptali kaydettiyse söyler', async () => {
    const soon = new Date(Date.now() + 5 * 60 * 60 * 1000).toISOString()
    await open([viewerWith('participant', 'approved', { startTime: soon }), othersListing({ startTime: soon })], {
      [WITHDRAW]: jsonResponse({ joinRequest: joinRequest({ status: 'withdrawn' }), lastMinuteCancellation: true }),
    })

    await userEvent.click(screen.getByRole('button', { name: 'Leave activity' }))
    expect(screen.getByText(/lowers your trust score/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Yes, leave' }))

    expect(
      await screen.findByText('You left the activity. This was recorded as a last-minute cancellation.'),
    ).toBeInTheDocument()
  })

  it('ayrılma onayından vazgeçilebilir', async () => {
    await open([viewerWith('participant', 'approved')])
    await userEvent.click(screen.getByRole('button', { name: 'Leave activity' }))
    await userEvent.click(screen.getByRole('button', { name: 'Stay' }))
    expect(screen.getByRole('button', { name: 'Leave activity' })).toBeInTheDocument()
  })

  describe('US-20: bekleme listesi teklifi', () => {
    const offered = joinRequest({
      status: 'offered',
      offer: { offeredAt: '2026-12-08T10:00:00+03:00', expiresAt: '2027-01-08T12:00:00+03:00' },
    })
    const myRequests = jsonResponse({ page: 1, pageSize: 100, totalItems: 1, items: [offered] })

    it('US-20-S2: teklifin son zamanını gösterir; "I\'m joining" ile katılımcı olur', async () => {
      const { fetchMock } = await open([viewerWith('applicant', 'offered'), viewerWith('participant', 'approved')], {
        'GET /users/me/join-requests': myRequests,
        [`POST /join-requests/${REQUEST_ID}/offer/accept`]: jsonResponse(joinRequest({ status: 'approved' })),
      })

      expect(await screen.findByText(/Confirm before Fri, 8 January 2027.*12:00/)).toBeInTheDocument()
      const query = fetchMock.mock.calls.find(([url]) => String(url).includes('/users/me/join-requests'))![0]
      expect(String(query)).toContain('status=offered')
      expect(String(query)).toContain('upcomingOnly=false')

      await userEvent.click(screen.getByRole('button', { name: "I'm joining" }))

      expect(await screen.findByText('Neşet Suyu entrance')).toBeInTheDocument()
    })

    it('US-20-S4: "I can\'t come" ile teklifi reddeder, iptal kaydedilmez', async () => {
      await open([viewerWith('applicant', 'offered'), viewerWith('none', 'withdrawn')], {
        'GET /users/me/join-requests': myRequests,
        [`POST /join-requests/${REQUEST_ID}/offer/decline`]: jsonResponse(joinRequest({ status: 'withdrawn' })),
      })

      await userEvent.click(screen.getByRole('button', { name: "I can't come" }))

      expect(await screen.findByText('You declined the place. No cancellation is recorded.')).toBeInTheDocument()
    })

    it('teklifin süresi bu arada dolduysa (409) güncel durum gösterilir', async () => {
      await open([viewerWith('applicant', 'offered'), viewerWith('none', 'expired')], {
        'GET /users/me/join-requests': myRequests,
        [`POST /join-requests/${REQUEST_ID}/offer/accept`]: problem(409, 'OFFER_EXPIRED', 'The deadline of this offer passed.'),
      })

      await userEvent.click(screen.getByRole('button', { name: "I'm joining" }))

      expect(await within(panel()).findByRole('alert')).toHaveTextContent('The deadline of this offer passed.')
    })
  })

  it('işlem sürerken oturum kapanırsa eski işlemin sonucu ziyaretçi görünümüne yazılmaz', async () => {
    let answer!: (response: Response) => void
    // Sayfa açıkken süresi dolacak bir oturum: sayfa kapanmadan ziyaretçi görünümüne döner.
    saveSession({ token: 'short', expiresAt: new Date(Date.now() + 2500).toISOString() })
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [LISTING]: jsonResponse(othersListing()),
      [JOIN]: () => new Promise<Response>((resolve) => (answer = resolve)),
    })
    renderApp(`/listings/${LISTING_ID}`)
    await userEvent.click(await screen.findByRole('button', { name: 'Request to join' }))
    // Önkoşul: istek oturum açıkken gönderildi ve yanıt bekliyor.
    await waitFor(() => expect(answer).toBeDefined())

    expect(
      await screen.findByRole('link', { name: 'Sign in to join' }, { timeout: 5000 }),
    ).toBeInTheDocument()
    await act(async () => answer(jsonResponse(joinRequest({ status: 'approved' }), 201)))

    expect(screen.queryByText(/You're in!/)).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Sign in to join' })).toBeInTheDocument()
  }, 10_000)
})
