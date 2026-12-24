import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { Club, ClubEvent, ClubMember, MembershipRequest } from '@/lib/club-api'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

// Kabul senaryoları: tests/features/t07_clubs.feature (US-14, US-15-S3, US-34).

const CLUB_ID = '33333333-3333-4333-8333-333333333333'
const ITU = { id: 'itu', name: 'Istanbul Technical University' }
const ELIF = { id: '55555555-5555-4555-8555-555555555555', displayName: 'Elif Admin' }
const CAN = { id: '66666666-6666-4666-8666-666666666666', displayName: 'Can Student' }

function club(viewer: Club['viewer'], overrides: Partial<Club> = {}): Club {
  return {
    id: CLUB_ID,
    name: 'ITU Outdoor Club',
    university: ITU,
    description: 'Weekend hikes, camping and climbing courses.',
    logoUrl: null,
    memberCount: 12,
    status: 'active',
    createdAt: '2026-11-01T10:00:00+03:00',
    viewer,
    ...overrides,
  }
}

const NONE = { role: 'none', membershipRequestStatus: null } as const
const EVENT: ClubEvent = {
  id: '77777777-7777-4777-8777-777777777777',
  title: 'Belgrad Forest hike',
  startTime: '2026-12-12T09:00:00+03:00',
  publicArea: { district: 'Sarıyer', city: 'İstanbul' },
  placesLeft: 4,
  waitlistOnly: false,
  audience: 'club_members',
  status: 'open',
}

const CLUB = `GET /clubs/${CLUB_ID}`
const EVENTS = `GET /listings?clubId=${CLUB_ID}&page=1&pageSize=20`
const MEMBERS = `GET /clubs/${CLUB_ID}/members?page=1&pageSize=20`
const REQUESTS = `GET /clubs/${CLUB_ID}/membership-requests?status=pending&page=1&pageSize=20`

const page = <T,>(items: T[]) => jsonResponse({ page: 1, pageSize: 20, totalItems: items.length, items })
const member = (user: { id: string; displayName: string }, role: ClubMember['role']): ClubMember => ({
  user,
  role,
  joinedAt: '2026-11-02T10:00:00+03:00',
})
const ME_ADMIN = member({ id: USER.id, displayName: USER.displayName }, 'admin')

type Handlers = Parameters<typeof stubApi>[0]

/** Oturumlu kullanıcı; `sent` değişiklik isteklerini (yöntem, yol, gövde) toplar. */
function signedIn(handlers: Handlers) {
  startSignedIn()
  const sent: { key: string; body: unknown }[] = []
  const wrapped = Object.fromEntries(
    Object.entries(handlers).map(([key, handler]) => [
      key,
      (init: RequestInit | undefined) => {
        if (!key.startsWith('GET ')) {
          sent.push({ key, body: init?.body ? JSON.parse(String(init.body)) : undefined })
        }
        return typeof handler === 'function' ? handler(init) : handler.clone()
      },
    ]),
  )
  stubApi({ 'GET /users/me': jsonResponse(USER), [EVENTS]: page([]), ...wrapped })
  return sent
}

async function openClub() {
  renderApp(`/clubs/${CLUB_ID}`)
  await screen.findByRole('heading', { name: 'ITU Outdoor Club' })
}

const membership = () => screen.getByRole('region', { name: 'Membership' })

describe('US-34: kulüp sayfası', () => {
  it('US-34-S1: ziyaretçi açıklamayı, üye sayısını ve yaklaşan resmi etkinlikleri görür', async () => {
    // Oturum yok: üye listesi ucu tanımlı değil, istenirse test düşer.
    stubApi({ [CLUB]: jsonResponse(club(NONE)), [EVENTS]: page([EVENT]) })
    await openClub()

    expect(screen.getByText('Weekend hikes, camping and climbing courses.')).toBeInTheDocument()
    expect(screen.getByText('12 members')).toBeInTheDocument()
    expect(screen.getByText('Istanbul Technical University')).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: 'Belgrad Forest hike' })).toBeInTheDocument()
    expect(within(membership()).getByRole('link', { name: 'Sign in' })).toHaveAttribute('href', '/login')
    expect(membership()).toHaveTextContent('Sign in to request membership.')
    expect(screen.queryByRole('heading', { name: 'Members' })).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Manage club' })).not.toBeInTheDocument()
  })

  it('US-15-S3: kulübün resmi etkinliği yaklaşan etkinliklerde, ilan detayına bağlantıyla görünür', async () => {
    signedIn({ [CLUB]: jsonResponse(club(NONE)), [EVENTS]: page([EVENT]), [MEMBERS]: page([]) })
    await openClub()

    const events = await screen.findByRole('list', { name: 'Upcoming events' })
    const item = within(events).getByRole('listitem')
    expect(within(item).getByRole('link', { name: 'Belgrad Forest hike' })).toHaveAttribute(
      'href',
      `/listings/${EVENT.id}`,
    )
    expect(item).toHaveTextContent('Sat 12 Dec, 09:00')
    expect(item).toHaveTextContent('Sarıyer')
    expect(item).toHaveTextContent('4 places left')
    expect(item).toHaveTextContent('Club members only')
  })

  it('etkinlik yoksa bunu söyler', async () => {
    signedIn({ [CLUB]: jsonResponse(club(NONE)), [MEMBERS]: page([]) })
    await openClub()

    expect(await screen.findByText('No upcoming official events.')).toBeInTheDocument()
  })

  it('US-34-S2: üyelik isteği gönderir; istek beklemede görünür', async () => {
    let viewer: Club['viewer'] = NONE
    const sent = signedIn({
      [CLUB]: () => jsonResponse(club(viewer)),
      [MEMBERS]: page([]),
      [`POST /clubs/${CLUB_ID}/membership-requests`]: () => {
        viewer = { role: 'none', membershipRequestStatus: 'pending' }
        return jsonResponse({ id: 'mr1', status: 'pending' }, 201)
      },
    })
    await openClub()

    await userEvent.click(within(membership()).getByRole('button', { name: 'Request membership' }))
    await userEvent.type(screen.getByLabelText(/Message to the administrators/), '  I love hiking.  ')
    await userEvent.click(screen.getByRole('button', { name: 'Send request' }))

    expect(await screen.findByText(/Membership requested\. The club administrators were notified\./)).toBeInTheDocument()
    expect(sent).toEqual([
      { key: `POST /clubs/${CLUB_ID}/membership-requests`, body: { message: 'I love hiking.' } },
    ])
    expect(await within(membership()).findByText(/Request pending/)).toBeInTheDocument()
    expect(within(membership()).queryByRole('button', { name: 'Request membership' })).not.toBeInTheDocument()
  })

  it('boş mesaj null gider; zaten istek varsa sunucunun mesajı gösterilir', async () => {
    const sent = signedIn({
      [CLUB]: jsonResponse(club(NONE)),
      [MEMBERS]: page([]),
      [`POST /clubs/${CLUB_ID}/membership-requests`]: problem(
        409,
        'MEMBERSHIP_ALREADY_REQUESTED',
        'You have already requested membership. Wait for the club’s answer.',
      ),
    })
    await openClub()

    await userEvent.click(screen.getByRole('button', { name: 'Request membership' }))
    await userEvent.click(screen.getByRole('button', { name: 'Send request' }))

    expect(await within(membership()).findByRole('alert')).toHaveTextContent('You have already requested membership.')
    expect(sent[0]!.body).toEqual({ message: null })
  })

  it('reddedilen istekten sonra yeniden istek gönderilebilir', async () => {
    signedIn({ [CLUB]: jsonResponse(club({ role: 'none', membershipRequestStatus: 'rejected' })), [MEMBERS]: page([]) })
    await openClub()

    expect(membership()).toHaveTextContent('Your last request was declined. You can ask again.')
    expect(within(membership()).getByRole('button', { name: 'Request membership' })).toBeInTheDocument()
  })

  it('bilinmeyen kulüpte "Club not found" gösterir', async () => {
    signedIn({ [CLUB]: problem(404, 'NOT_FOUND', 'This club does not exist.') })
    renderApp(`/clubs/${CLUB_ID}`)

    expect(await screen.findByRole('heading', { name: 'Club not found' })).toBeInTheDocument()
  })

  it('US-13-S1: bekleyen kulübü yalnızca başvuran görür; onay bekleniyor notu çıkar', async () => {
    signedIn({ [CLUB]: jsonResponse(club(NONE, { status: 'pending', memberCount: 0 })) })
    await openClub()

    expect(screen.getByRole('note')).toHaveTextContent('Awaiting moderator approval')
    expect(screen.queryByRole('region', { name: 'Membership' })).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Upcoming events' })).not.toBeInTheDocument()
  })
})

describe('US-14: üye görünümü', () => {
  it('US-14-S4: normal üye üye listesini görür ama değiştiremez', async () => {
    signedIn({
      [CLUB]: jsonResponse(club({ role: 'member', membershipRequestStatus: 'accepted' })),
      [MEMBERS]: page([member(ELIF, 'admin'), member({ id: USER.id, displayName: USER.displayName }, 'member')]),
    })
    await openClub()

    expect(membership()).toHaveTextContent('You are a member of this club.')
    const members = await screen.findByRole('list', { name: 'Members' })
    expect(within(members).getAllByRole('listitem')).toHaveLength(2)
    expect(members).toHaveTextContent('Ada Lovelace (you)')
    expect(within(members).queryByRole('button')).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Manage club' })).not.toBeInTheDocument()
  })

  it('üye onay adımından sonra kulüpten ayrılır', async () => {
    let viewer: Club['viewer'] = { role: 'member', membershipRequestStatus: 'accepted' }
    const sent = signedIn({
      [CLUB]: () => jsonResponse(club(viewer)),
      [MEMBERS]: page([]),
      [`DELETE /clubs/${CLUB_ID}/members/me`]: () => {
        viewer = NONE
        return new Response(null, { status: 204 })
      },
    })
    await openClub()

    await userEvent.click(screen.getByRole('button', { name: 'Leave club' }))
    expect(sent).toEqual([])
    await userEvent.click(screen.getByRole('button', { name: 'Confirm leaving' }))

    expect(await screen.findByText('You left ITU Outdoor Club.')).toBeInTheDocument()
    expect(await within(membership()).findByRole('button', { name: 'Request membership' })).toBeInTheDocument()
  })
})

describe('US-14: kulüp yöneticisi', () => {
  const ADMIN_VIEWER = { role: 'admin', membershipRequestStatus: null } as const
  const CAN_REQUEST: MembershipRequest = {
    id: 'mr-can',
    clubId: CLUB_ID,
    user: CAN,
    message: 'I want to join the hikes.',
    status: 'pending',
    createdAt: '2026-12-05T10:00:00+03:00',
    decidedAt: null,
  }

  it('US-14-S1: üyelik isteğini kabul eder; öğrenci üye listesinde görünür', async () => {
    let requests = [CAN_REQUEST]
    let members = [ME_ADMIN]
    const sent = signedIn({
      [CLUB]: () => jsonResponse(club(ADMIN_VIEWER, { memberCount: members.length })),
      [REQUESTS]: () => page(requests),
      [MEMBERS]: () => page(members),
      [`POST /clubs/${CLUB_ID}/membership-requests/mr-can/accept`]: () => {
        requests = []
        members = [ME_ADMIN, member(CAN, 'member')]
        return jsonResponse({ ...CAN_REQUEST, status: 'accepted' })
      },
    })
    await openClub()

    const pending = await screen.findByRole('list', { name: 'Membership requests' })
    expect(pending).toHaveTextContent('Can Student')
    expect(pending).toHaveTextContent('I want to join the hikes.')
    await userEvent.click(within(pending).getByRole('button', { name: 'Accept Can Student' }))

    expect(await screen.findByText('Can Student is now a member.')).toBeInTheDocument()
    expect(sent.map((entry) => entry.key)).toEqual([`POST /clubs/${CLUB_ID}/membership-requests/mr-can/accept`])
    expect(await screen.findByText('No pending requests.')).toBeInTheDocument()
    expect(await within(screen.getByRole('list', { name: 'Members' })).findByRole('link', { name: 'Can Student' })).toBeInTheDocument()
    expect(await screen.findByText('2 members')).toBeInTheDocument()
  })

  it('üyelik isteğini reddeder', async () => {
    let requests = [CAN_REQUEST]
    signedIn({
      [CLUB]: jsonResponse(club(ADMIN_VIEWER)),
      [REQUESTS]: () => page(requests),
      [MEMBERS]: page([ME_ADMIN]),
      [`POST /clubs/${CLUB_ID}/membership-requests/mr-can/reject`]: () => {
        requests = []
        return jsonResponse({ ...CAN_REQUEST, status: 'rejected' })
      },
    })
    await openClub()

    await userEvent.click(await screen.findByRole('button', { name: 'Decline Can Student' }))

    expect(await screen.findByText('Can Student’s request was declined.')).toBeInTheDocument()
    expect(await screen.findByText('No pending requests.')).toBeInTheDocument()
  })

  it('US-14-S2: üyeye yönetici rolü verir', async () => {
    let members = [ME_ADMIN, member(CAN, 'member')]
    const sent = signedIn({
      [CLUB]: jsonResponse(club(ADMIN_VIEWER)),
      [REQUESTS]: page([]),
      [MEMBERS]: () => page(members),
      [`PATCH /clubs/${CLUB_ID}/members/${CAN.id}`]: () => {
        members = [ME_ADMIN, member(CAN, 'admin')]
        return jsonResponse(member(CAN, 'admin'))
      },
    })
    await openClub()

    await userEvent.click(await screen.findByRole('button', { name: 'Make Can Student an administrator' }))

    expect(await screen.findByText('Can Student is now an administrator.')).toBeInTheDocument()
    expect(sent).toEqual([{ key: `PATCH /clubs/${CLUB_ID}/members/${CAN.id}`, body: { role: 'admin' } }])
    expect(await screen.findByRole('button', { name: 'Make Can Student a regular member' })).toBeInTheDocument()
  })

  it('US-14-S3: üyeyi onay adımından sonra çıkarır', async () => {
    let members = [ME_ADMIN, member(CAN, 'member')]
    const sent = signedIn({
      [CLUB]: jsonResponse(club(ADMIN_VIEWER)),
      [REQUESTS]: page([]),
      [MEMBERS]: () => page(members),
      [`DELETE /clubs/${CLUB_ID}/members/${CAN.id}`]: () => {
        members = [ME_ADMIN]
        return new Response(null, { status: 204 })
      },
    })
    await openClub()

    await userEvent.click(await screen.findByRole('button', { name: 'Remove Can Student' }))
    expect(sent).toEqual([])
    expect(screen.getByText('Remove Can Student from the club?')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Confirm removal' }))

    expect(await screen.findByText('Can Student was removed from the club.')).toBeInTheDocument()
    await waitFor(() =>
      expect(within(screen.getByRole('list', { name: 'Members' })).getAllByRole('listitem')).toHaveLength(1),
    )
  })

  it('US-14-S5: tek yönetici kendi rolünü bırakamaz ve kendini çıkaramaz; düğmeler kapalı, nedeni yazılı', async () => {
    const sent = signedIn({
      [CLUB]: jsonResponse(club(ADMIN_VIEWER)),
      [REQUESTS]: page([]),
      [MEMBERS]: page([ME_ADMIN, member(CAN, 'member')]),
    })
    await openClub()

    const demote = await screen.findByRole('button', { name: 'Make Ada Lovelace a regular member' })
    const remove = screen.getByRole('button', { name: 'Remove Ada Lovelace' })
    expect(demote).toBeDisabled()
    expect(remove).toBeDisabled()
    expect(demote).toHaveAccessibleDescription(
      'You are the only administrator. Make another member an administrator first.',
    )
    // Diğer üyelerin düğmeleri etkilenmez.
    expect(screen.getByRole('button', { name: 'Make Can Student an administrator' })).toBeEnabled()
    expect(sent).toEqual([])
  })

  it('US-14-S5: başka yönetici varken kendi rolünü bırakma düğmesi açıktır', async () => {
    signedIn({
      [CLUB]: jsonResponse(club(ADMIN_VIEWER)),
      [REQUESTS]: page([]),
      [MEMBERS]: page([ME_ADMIN, member(ELIF, 'admin')]),
    })
    await openClub()

    expect(await screen.findByRole('button', { name: 'Make Ada Lovelace a regular member' })).toBeEnabled()
    expect(screen.getByRole('button', { name: 'Remove Ada Lovelace' })).toBeEnabled()
    expect(screen.queryByText(/You are the only administrator/)).not.toBeInTheDocument()
  })

  it('US-14-S5: sunucu LAST_ADMIN dönerse uyarı çıkar, rol değişmez ve oturum açık kalır', async () => {
    // Liste eskiyse (öteki yönetici bu arada rolünü bıraktı) düğme açık görünür; karar backend'in.
    const NEEDS_ADMIN = 'A club needs at least one administrator. Appoint another administrator first.'
    signedIn({
      [CLUB]: jsonResponse(club(ADMIN_VIEWER)),
      [REQUESTS]: page([]),
      [MEMBERS]: page([ME_ADMIN, member(ELIF, 'admin')]),
      [`PATCH /clubs/${CLUB_ID}/members/${USER.id}`]: problem(409, 'LAST_ADMIN', NEEDS_ADMIN),
      [`DELETE /clubs/${CLUB_ID}/members/me`]: problem(409, 'LAST_ADMIN', NEEDS_ADMIN),
    })
    await openClub()

    await userEvent.click(await screen.findByRole('button', { name: 'Make Ada Lovelace a regular member' }))
    const members = screen.getByRole('list', { name: 'Members' }).parentElement!
    expect(await within(members).findByRole('alert')).toHaveTextContent(NEEDS_ADMIN)
    expect(within(members).getAllByText('Admin')).toHaveLength(2)
    expect(screen.getByRole('heading', { name: 'ITU Outdoor Club' })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Sign in' })).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Leave club' }))
    await userEvent.click(screen.getByRole('button', { name: 'Confirm leaving' }))
    expect(await within(membership()).findByRole('alert')).toHaveTextContent(NEEDS_ADMIN)
    expect(screen.queryByRole('link', { name: 'Sign in' })).not.toBeInTheDocument()
  })
})
