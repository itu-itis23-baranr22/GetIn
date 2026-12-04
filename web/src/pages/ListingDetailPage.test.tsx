import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { ListingDetail } from '@/lib/listings-api'
import { LISTING_ID, listing, othersListing } from '@/test/listings'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

function setup(current: ListingDetail, extra: Parameters<typeof stubApi>[0] = {}) {
  startSignedIn()
  return stubApi({
    'GET /users/me': jsonResponse(USER),
    [`GET /listings/${LISTING_ID}`]: jsonResponse(current),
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
})
