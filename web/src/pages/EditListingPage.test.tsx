import { fireEvent, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { ListingDetail } from '@/lib/listings-api'
import { CATEGORIES, LISTING_ID, listing, othersListing } from '@/test/listings'
import { jsonResponse, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

vi.mock('@/components/LocationPicker', () => ({
  default: ({ onChange }: { onChange: (point: { lat: number; lng: number }) => void }) => (
    <button type="button" onClick={() => onChange({ lat: 41.2, lng: 29.0 })}>
      Pick test point
    </button>
  ),
}))

function setup(current: ListingDetail = listing()) {
  startSignedIn()
  return stubApi({
    'GET /users/me': jsonResponse(USER),
    'GET /categories': jsonResponse(CATEGORIES),
    [`GET /listings/${LISTING_ID}`]: jsonResponse(current),
    [`PATCH /listings/${LISTING_ID}`]: jsonResponse(current),
  })
}

function patchBodies(fetchMock: ReturnType<typeof setup>) {
  return fetchMock.mock.calls
    .filter(([, init]) => init?.method === 'PATCH')
    .map(([, init]) => JSON.parse(init!.body as string))
}

const save = () => userEvent.click(screen.getByRole('button', { name: 'Save changes' }))

describe('EditListingPage', () => {
  it('formu ilanın değerleriyle, İstanbul saatiyle doldurur', async () => {
    setup()
    renderApp(`/listings/${LISTING_ID}/edit`)

    expect(await screen.findByRole('heading', { name: 'Edit listing' })).toBeInTheDocument()
    expect(screen.getByLabelText('Title')).toHaveValue('Belgrad Forest walk')
    expect(screen.getByLabelText('Date')).toHaveValue('2027-01-10')
    expect(screen.getByLabelText('Start time (Istanbul)')).toHaveValue('09:00')
    expect(screen.getByLabelText('Duration (minutes)')).toHaveValue(150)
    expect(screen.getByLabelText('Meeting point description')).toHaveValue('Neşet Suyu entrance')
  })

  it('yalnızca değişen alanları gönderir', async () => {
    const fetchMock = setup()
    renderApp(`/listings/${LISTING_ID}/edit`)
    await screen.findByRole('heading', { name: 'Edit listing' })

    const capacity = screen.getByLabelText('Capacity')
    await userEvent.clear(capacity)
    await userEvent.type(capacity, '10')
    fireEvent.change(screen.getByLabelText('Date'), { target: { value: '2027-01-11' } })
    fireEvent.change(screen.getByLabelText('Start time (Istanbul)'), { target: { value: '10:30' } })
    await userEvent.click(await screen.findByRole('button', { name: 'Pick test point' }))
    await save()

    expect(await screen.findByRole('heading', { name: 'Belgrad Forest walk' })).toBeInTheDocument()
    expect(patchBodies(fetchMock)).toEqual([
      {
        startTime: '2027-01-11T10:30:00+03:00',
        capacity: 10,
        location: { lat: 41.2, lng: 29.0, address: 'Neşet Suyu entrance' },
      },
    ])
  })

  it('değişiklik yoksa istek göndermeden ilana döner', async () => {
    const fetchMock = setup()
    renderApp(`/listings/${LISTING_ID}/edit`)
    await screen.findByRole('heading', { name: 'Edit listing' })
    await save()

    expect(await screen.findByRole('heading', { name: 'Belgrad Forest walk' })).toBeInTheDocument()
    expect(patchBodies(fetchMock)).toEqual([])
  })

  describe('regresyon: yalnızca kulüp üyelerine açık ilan (club_members)', () => {
    const CLUB = { id: '33333333-3333-4333-8333-333333333333', name: 'ITU Outdoor Club', logoUrl: null }
    const membersOnly = () => listing({ club: CLUB, audience: 'club_members' })

    it('form kitleyi "Members of this club" olarak gösterir; değiştirilemez', async () => {
      setup(membersOnly())
      renderApp(`/listings/${LISTING_ID}/edit`)
      await screen.findByRole('heading', { name: 'Edit listing' })

      const audience = screen.getByLabelText('Who can join')
      expect(audience).toHaveDisplayValue('Members of this club')
      expect(audience).toBeDisabled()
    })

    it('başka bir alan değişince PATCH audience içermez', async () => {
      const fetchMock = setup(membersOnly())
      renderApp(`/listings/${LISTING_ID}/edit`)
      await screen.findByRole('heading', { name: 'Edit listing' })

      await userEvent.clear(screen.getByLabelText('Title'))
      await userEvent.type(screen.getByLabelText('Title'), 'Members walk')
      await save()

      await screen.findByRole('heading', { name: 'Belgrad Forest walk' })
      expect(patchBodies(fetchMock)).toEqual([{ title: 'Members walk' }])
    })

    it('kulüp ilanı herkese açıksa sonradan yalnızca üyelere kısıtlanamaz', async () => {
      setup(listing({ club: CLUB, audience: 'everyone' }))
      renderApp(`/listings/${LISTING_ID}/edit`)
      await screen.findByRole('heading', { name: 'Edit listing' })

      const audience = screen.getByLabelText('Who can join')
      expect(audience).toBeEnabled()
      expect(screen.queryByRole('option', { name: 'Members of this club' })).not.toBeInTheDocument()
    })
  })

  it('başkasının ilanında formu göstermez', async () => {
    setup(othersListing())
    renderApp(`/listings/${LISTING_ID}/edit`)

    expect(
      await screen.findByText('Only the organizer can change this listing.'),
    ).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Save changes' })).not.toBeInTheDocument()
  })

  it('iptal edilmiş ilan düzenlenemez', async () => {
    setup(listing({ status: 'cancelled' }))
    renderApp(`/listings/${LISTING_ID}/edit`)

    expect(await screen.findByText('This listing can no longer be changed.')).toBeInTheDocument()
  })
})

describe('EditListingPage: en az katılımcı (#171)', () => {
  const field = () => screen.getByLabelText('Minimum participants (optional)')
  const open = async (current: ListingDetail) => {
    const fetchMock = setup(current)
    renderApp(`/listings/${LISTING_ID}/edit`)
    await screen.findByRole('heading', { name: 'Edit listing' })
    return fetchMock
  }

  it('kayıtlı değeri gösterir; düşürülünce yalnızca o gönderilir, boşaltılınca null', async () => {
    const fetchMock = await open(listing({ minParticipants: 6 }))
    expect(field()).toHaveValue(6)

    await userEvent.clear(field())
    await userEvent.type(field(), '4')
    await save()
    await screen.findByRole('heading', { name: 'Belgrad Forest walk' })
    expect(patchBodies(fetchMock)).toEqual([{ minParticipants: 4 }])
  })

  it('kuralı kaldırmak için boşaltılınca null gönderir', async () => {
    const fetchMock = await open(listing({ minParticipants: 6 }))

    await userEvent.clear(field())
    await save()
    await screen.findByRole('heading', { name: 'Belgrad Forest walk' })
    expect(patchBodies(fetchMock)).toEqual([{ minParticipants: null }])
  })

  it('biri katıldıktan sonra yükseltmeye izin vermez', async () => {
    // participantCount 3: organizatör + 2 onaylı.
    const fetchMock = await open(listing({ minParticipants: 6, participantCount: 3 }))

    await userEvent.clear(field())
    await userEvent.type(field(), '7')
    await save()

    expect(
      screen.getByText(
        'The minimum number of participants cannot be raised after someone has joined. You can still lower it.',
      ),
    ).toBeInTheDocument()
    expect(patchBodies(fetchMock)).toEqual([])
  })

  it('başlangıca 3 saatten az kaldıysa alan salt okunurdur', async () => {
    const soon = new Date(Date.now() + 2 * 60 * 60 * 1000).toISOString()
    await open(listing({ minParticipants: 6, startTime: soon }))

    expect(field()).toHaveAttribute('readonly')
    expect(
      screen.getByText('It can no longer be changed: the activity starts in less than 3 hours.'),
    ).toBeInTheDocument()
  })
})
