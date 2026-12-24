import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { ListingDetail } from '@/lib/listings-api'
import { saveSession } from '@/lib/auth-storage'
import { joinRequest, LISTING_ID, listing, othersListing, viewerWith } from '@/test/listings'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

const EMPTY_PAGE = { page: 1, pageSize: 100, totalItems: 0, items: [] }
const MESSAGES = `GET /listings/${LISTING_ID}/messages`
const NO_MESSAGES = { items: [], nextCursor: null, syncedAt: '2026-12-04T12:00:00+03:00' }

function setup(current: ListingDetail, extra: Parameters<typeof stubApi>[0] = {}) {
  startSignedIn()
  return stubApi({
    'GET /users/me': jsonResponse(USER),
    [`GET /listings/${LISTING_ID}`]: jsonResponse(current),
    // Organizatör paneli istekleri ve katılımcıları ister.
    [`GET /listings/${LISTING_ID}/join-requests`]: jsonResponse(EMPTY_PAGE),
    [`GET /listings/${LISTING_ID}/participants`]: jsonResponse({ organizer: current.organizer, items: [] }),
    // Organizatör ve onaylı katılımcı mesaj panosunu görür.
    [MESSAGES]: jsonResponse(NO_MESSAGES),
    ...extra,
  })
}

async function open(current: ListingDetail, extra: Parameters<typeof stubApi>[0] = {}) {
  const fetchMock = setup(current, extra)
  renderApp(`/listings/${LISTING_ID}`)
  await screen.findByRole('heading', { name: current.title })
  return fetchMock
}

describe('ListingDetailPage', () => {
  it('ilanın ayrıntılarını İstanbul saatiyle gösterir', async () => {
    await open(listing({ requirements: 'Walking shoes' }))

    expect(screen.getByText('Hiking · Open')).toBeInTheDocument()
    expect(screen.getByText(/10 January 2027.*09:00 · 2 h 30 min/)).toBeInTheDocument()
    expect(screen.getByText('5 of 8 left')).toBeInTheDocument()
    expect(screen.getByText('Walking shoes')).toBeInTheDocument()
  })

  it('organizatör tam buluşma noktasını görür', async () => {
    await open(listing())

    expect(screen.getByText('Neşet Suyu entrance')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Open on the map' })).toHaveAttribute(
      'href',
      expect.stringContaining('mlat=41.1795&mlon=28.985'),
    )
  })

  it('diğerleri yalnızca ilçeyi görür ve düzenleme düğmeleri yoktur', async () => {
    await open(othersListing())

    expect(screen.getByText('Sarıyer, İstanbul')).toBeInTheDocument()
    expect(
      screen.getByText('The exact meeting point is shared with approved participants.'),
    ).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Open on the map' })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Edit listing' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Cancel listing' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Grace Hopper' })).toHaveAttribute(
      'href',
      '/users/55555555-5555-4555-8555-555555555555',
    )
    expect(screen.getByText('Often cancels')).toBeInTheDocument()
  })

  it('organizatör doğrulanmış öğrenciyse rozeti üniversite adıyla gösterir (FR-08)', async () => {
    const current = othersListing()
    await open({
      ...current,
      organizer: {
        ...current.organizer,
        verifiedStudent: { universityId: 'itu', universityName: 'Istanbul Technical University' },
      },
    })

    expect(
      screen.getByText('✓ Verified student · Istanbul Technical University'),
    ).toBeInTheDocument()
  })

  it('organizatör doğrulanmamışsa öğrenci rozeti gösterilmez', async () => {
    const current = othersListing()
    await open({ ...current, organizer: { ...current.organizer, verifiedStudent: null } })

    expect(screen.queryByText(/Verified student/)).not.toBeInTheDocument()
  })

  it('giriş yapmamış ziyaretçi de ilanı görebilir', async () => {
    stubApi({ [`GET /listings/${LISTING_ID}`]: jsonResponse(othersListing()) })
    renderApp(`/listings/${LISTING_ID}`)

    expect(await screen.findByRole('heading', { name: 'Belgrad Forest walk' })).toBeInTheDocument()
  })

  it('olmayan ilan için 404 gösterir', async () => {
    setup(listing(), {
      [`GET /listings/${LISTING_ID}`]: problem(404, 'LISTING_NOT_FOUND', 'Not found'),
    })
    renderApp(`/listings/${LISTING_ID}`)

    expect(await screen.findByRole('heading', { name: 'Listing not found' })).toBeInTheDocument()
  })

  it('organizatör inceleme notunu görür', async () => {
    await open(listing({ moderationStatus: 'under_review' }))
    expect(screen.getByText(/This listing is under review/)).toBeInTheDocument()
  })

  it('başlamış ilanda düzenleme ve iptal yoktur', async () => {
    await open(listing({ status: 'started' }))
    expect(screen.queryByRole('link', { name: 'Edit listing' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Cancel listing' })).not.toBeInTheDocument()
  })

  it('organizatör ilanı gerekçesiyle iptal eder', async () => {
    const fetchMock = await open(listing(), {
      [`POST /listings/${LISTING_ID}/cancel`]: jsonResponse({
        listing: listing({ status: 'cancelled' }),
        lateCancellation: false,
        notifiedUsers: 3,
      }),
    })

    await userEvent.click(screen.getByRole('button', { name: 'Cancel listing' }))
    await userEvent.type(screen.getByLabelText('Reason (optional)'), 'Heavy rain expected')
    await userEvent.click(screen.getByRole('button', { name: 'Confirm cancellation' }))

    expect(
      await screen.findByText('Listing cancelled. 3 people were notified.'),
    ).toBeInTheDocument()
    expect(screen.getByText('Hiking · Cancelled')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Edit listing' })).not.toBeInTheDocument()
    const body = fetchMock.mock.calls.find(([url]) => String(url).endsWith('/cancel'))![1]!.body
    expect(JSON.parse(body as string)).toEqual({ reason: 'Heavy rain expected' })
  })

  it('son dakika iptalinde güven puanı uyarısı verir', async () => {
    await open(listing(), {
      [`POST /listings/${LISTING_ID}/cancel`]: jsonResponse({
        listing: listing({ status: 'cancelled' }),
        lateCancellation: true,
        notifiedUsers: 1,
      }),
    })

    await userEvent.click(screen.getByRole('button', { name: 'Cancel listing' }))
    await userEvent.click(screen.getByRole('button', { name: 'Confirm cancellation' }))

    const alert = await screen.findByText(/Listing cancelled\. 1 person was notified\./)
    expect(within(alert).getByText(/last-minute cancellation/)).toBeInTheDocument()
  })

  it('"Keep listing" paneli kapatır', async () => {
    await open(listing())
    await userEvent.click(screen.getByRole('button', { name: 'Cancel listing' }))
    await userEvent.click(screen.getByRole('button', { name: 'Keep listing' }))
    expect(screen.getByRole('button', { name: 'Cancel listing' })).toBeInTheDocument()
  })

  it('organizatör kendi ilanını şikayet edemez', async () => {
    await open(listing())
    expect(screen.queryByRole('button', { name: 'Report listing' })).not.toBeInTheDocument()
  })

  it.each([
    ['onaylı katılımcı', viewerWith('participant', 'approved')],
    ['isteği olmayan kullanıcı', othersListing()],
  ])('%s ilanı şikayet edebilir (US-29)', async (_name, current) => {
    await open(current)
    expect(screen.getByRole('button', { name: 'Report listing' })).toBeInTheDocument()
  })

  it('oturumsuz ziyaretçi mesaj panosunu ve ilan şikayet düğmesini görmez', async () => {
    stubApi({ [`GET /listings/${LISTING_ID}`]: jsonResponse(othersListing()) })
    renderApp(`/listings/${LISTING_ID}`)
    await screen.findByRole('heading', { name: 'Belgrad Forest walk' })

    expect(screen.queryByRole('region', { name: 'Message board' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Report listing' })).not.toBeInTheDocument()
  })

  describe('mesaj panosu (US-23)', () => {
    const board = () => screen.queryByRole('region', { name: 'Message board' })
    const messageCalls = (fetchMock: ReturnType<typeof setup>) =>
      fetchMock.mock.calls.filter(([url]) => String(url).includes('/messages'))

    it('organizatör panoyu görür ve başkasının mesajını silebilir', async () => {
      await open(listing(), {
        [MESSAGES]: jsonResponse({
          ...NO_MESSAGES,
          items: [
            {
              id: 'm1',
              author: { id: 'mert', displayName: 'Mert Participant' },
              body: 'I will be there.',
              moderationStatus: 'visible',
              deleted: false,
              createdAt: '2026-12-04T11:00:00+03:00',
              updatedAt: '2026-12-04T11:00:00+03:00',
              // #164: organizatör süresiz siler.
              canDelete: true,
              deletableUntil: null,
            },
          ],
        }),
      })

      expect(await within(board()!).findByText('I will be there.')).toBeInTheDocument()
      expect(
        within(board()!).getByRole('button', { name: 'Delete message from Mert Participant' }),
      ).toBeInTheDocument()
    })

    it('onaylı katılımcı panoyu görür ve mesaj yazabilir', async () => {
      await open(viewerWith('participant', 'approved'))

      expect(await within(board()!).findByLabelText('Write a message')).toBeInTheDocument()
    })

    it.each([
      ['isteği olmayan', othersListing()],
      ['isteği bekleyen', viewerWith('applicant', 'pending')],
    ])('%s kullanıcı panoyu görmez ve mesajlar istenmez', async (_name, current) => {
      const fetchMock = await open(current)

      expect(board()).not.toBeInTheDocument()
      expect(messageCalls(fetchMock)).toHaveLength(0)
    })

    it.each([
      ['organizatöre', listing({ status: 'cancelled' })],
      ['katılımcıya', viewerWith('participant', 'approved', { status: 'cancelled' })],
    ])('iptal edilmiş etkinlikte %s pano gösterilmez', async (_name, current) => {
      const fetchMock = await open(current)

      expect(board()).not.toBeInTheDocument()
      expect(messageCalls(fetchMock)).toHaveLength(0)
    })

    it('pano katılım bölümünün altında, etkinlik sonrası bölümünün üstündedir', async () => {
      await open(viewerWith('participant', 'approved', { status: 'completed' }), {
        [`GET /listings/${LISTING_ID}/ratings/mine`]: jsonResponse({
          windowOpen: false,
          windowClosesAt: '2026-01-01T12:00:00+03:00',
          attendees: [],
        }),
      })
      await screen.findByRole('region', { name: 'Ratings' })

      const order = screen.getAllByRole('region').map((region) => region.getAttribute('aria-label'))
      expect(order).toEqual(['Participation', 'Message board', 'Ratings'])
    })

    it('katılımcı olunca pano görünür', async () => {
      const views = [othersListing({ joinMode: 'open' }), viewerWith('participant', 'approved')]
      await open(views[0]!, {
        [`GET /listings/${LISTING_ID}`]: () => jsonResponse(views.length > 1 ? views.shift() : views[0]),
        [`POST /listings/${LISTING_ID}/join-requests`]: jsonResponse(
          joinRequest({ status: 'approved' }),
          201,
        ),
      })
      expect(board()).not.toBeInTheDocument()

      await userEvent.click(screen.getByRole('button', { name: /join/i }))

      expect(await screen.findByRole('region', { name: 'Message board' })).toBeInTheDocument()
    })
  })

  describe('oturum değişince yeniden yüklenir (#105 review)', () => {
    /** Token taşıyan istek organizatör görünümünü, taşımayan ziyaretçi görünümünü alır (FR-13). */
    function byAuthorization(init: RequestInit | undefined) {
      const signedIn = new Headers(init?.headers).has('Authorization')
      return jsonResponse(signedIn ? listing() : othersListing())
    }

    function expectVisitorView() {
      expect(screen.getByText('Sarıyer, İstanbul')).toBeInTheDocument()
      expect(screen.queryByText('Neşet Suyu entrance')).not.toBeInTheDocument()
      expect(screen.queryByRole('link', { name: 'Edit listing' })).not.toBeInTheDocument()
    }

    it('bir istek 401 alıp oturum kapanınca eski rol ve tam adres ekranda kalmaz', async () => {
      startSignedIn()
      stubApi({
        'GET /users/me': jsonResponse(USER),
        [`GET /listings/${LISTING_ID}`]: byAuthorization,
        [`GET /listings/${LISTING_ID}/join-requests`]: jsonResponse(EMPTY_PAGE),
        [`GET /listings/${LISTING_ID}/participants`]: jsonResponse({ organizer: listing().organizer, items: [] }),
        [`POST /listings/${LISTING_ID}/cancel`]: problem(401, 'UNAUTHENTICATED', 'Sign in again.'),
      })
      renderApp(`/listings/${LISTING_ID}`)
      expect(await screen.findByText('Neşet Suyu entrance')).toBeInTheDocument()

      await userEvent.click(screen.getByRole('button', { name: 'Cancel listing' }))
      await userEvent.click(screen.getByRole('button', { name: 'Confirm cancellation' }))

      expect(
        await screen.findByText('The exact meeting point is shared with approved participants.'),
      ).toBeInTheDocument()
      expectVisitorView()
    })

    it('hesap askıya alınınca (403 ACCOUNT_SUSPENDED) da ziyaretçi görünümüne döner', async () => {
      startSignedIn()
      stubApi({
        'GET /users/me': jsonResponse(USER),
        [`GET /listings/${LISTING_ID}`]: byAuthorization,
        [`GET /listings/${LISTING_ID}/join-requests`]: jsonResponse(EMPTY_PAGE),
        [`GET /listings/${LISTING_ID}/participants`]: jsonResponse({ organizer: listing().organizer, items: [] }),
        [`POST /listings/${LISTING_ID}/cancel`]: problem(403, 'ACCOUNT_SUSPENDED', 'Suspended.'),
      })
      renderApp(`/listings/${LISTING_ID}`)
      await screen.findByText('Neşet Suyu entrance')

      await userEvent.click(screen.getByRole('button', { name: 'Cancel listing' }))
      await userEvent.click(screen.getByRole('button', { name: 'Confirm cancellation' }))

      expect(
        await screen.findByText('The exact meeting point is shared with approved participants.'),
      ).toBeInTheDocument()
      expectVisitorView()
    })

    it('oturumun süresi sayfa açıkken dolunca yeniden yükler; geç gelen eski yanıt gösterilmez', async () => {
      let answerSignedIn!: (response: Response) => void
      saveSession({ token: 'short', expiresAt: new Date(Date.now() + 2000).toISOString() })
      stubApi({
        'GET /users/me': jsonResponse(USER),
        [`GET /listings/${LISTING_ID}`]: (init) =>
          new Headers(init?.headers).has('Authorization')
            ? new Promise<Response>((resolve) => (answerSignedIn = resolve))
            : jsonResponse(othersListing()),
      })
      renderApp(`/listings/${LISTING_ID}`)
      // Önkoşul: oturum açıkken ilan istendi ve yanıt bekliyor.
      await waitFor(() => expect(answerSignedIn).toBeDefined())

      // Süre dolunca oturum kapanır ve ilan ziyaretçi olarak yeniden istenir.
      expect(
        await screen.findByText(
          'The exact meeting point is shared with approved participants.',
          {},
          { timeout: 5000 },
        ),
      ).toBeInTheDocument()

      // Oturum açıkken atılan isteğin yanıtı şimdi geliyor: organizatör görünümüyle.
      await act(async () => {
        answerSignedIn(jsonResponse(listing()))
      })
      expectVisitorView()
    }, 10_000)

    it('oturum doğrulanırken istek atmaz; ilan bir kez istenir', async () => {
      const fetchMock = setup(listing())
      renderApp(`/listings/${LISTING_ID}`)
      await screen.findByRole('heading', { name: 'Belgrad Forest walk' })

      const listingCalls = fetchMock.mock.calls.filter(([url]) =>
        String(url).endsWith(`/listings/${LISTING_ID}`),
      )
      expect(listingCalls).toHaveLength(1)
      expect(new Headers(listingCalls[0][1]?.headers).has('Authorization')).toBe(true)
    })
  })
})

describe('ListingDetailPage: en az katılımcı (#171)', () => {
  const row = () => screen.getByText('Minimum').closest('div')!

  it('kural yoksa satır gösterilmez', async () => {
    await open(othersListing())
    expect(screen.queryByText('Minimum')).not.toBeInTheDocument()
  })

  it('"X / Y needed" sayısı participantCount\'tan gelir (placesLeft\'ten türetilmez)', async () => {
    await open(othersListing({ minParticipants: 11, participantCount: 6, capacity: 14, placesLeft: 2 }))

    expect(within(row()).getByText('6 / 11 needed')).toBeInTheDocument()
    expect(
      within(row()).getByText(/If fewer people have joined 3 hours before the start/),
    ).toBeInTheDocument()
  })

  it('sayıya ulaşıldıysa "Minimum reached" gösterir', async () => {
    await open(othersListing({ minParticipants: 4, participantCount: 4 }))
    expect(within(row()).getByText('Minimum reached')).toBeInTheDocument()
  })

  it('sistemin iptal ettiği ilanda iptal nedenini gösterir', async () => {
    await open(
      othersListing({
        status: 'cancelled',
        minParticipants: 6,
        participantCount: 3,
        cancelReason: 'Not enough participants',
        cancelledAt: '2027-01-10T06:00:00+03:00',
      }),
    )

    expect(
      screen.getByText('This activity was cancelled automatically: Not enough participants.'),
    ).toBeInTheDocument()
    expect(within(row()).getByText('6 people')).toBeInTheDocument()
  })

  it('organizatörün iptalinde (neden yok) bu mesaj çıkmaz', async () => {
    await open(othersListing({ status: 'cancelled', cancelledAt: '2027-01-09T10:00:00+03:00' }))
    expect(screen.queryByText(/cancelled automatically/)).not.toBeInTheDocument()
  })
})
