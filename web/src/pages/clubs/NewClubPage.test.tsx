import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { Club } from '@/lib/club-api'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

// Kabul senaryoları: tests/features/t07_clubs.feature (US-13).

const ITU = { id: '99999999-9999-4999-8999-999999999991', name: 'Istanbul Technical University' }
const VERIFIED = { ...USER, verifiedStudent: { universityId: ITU.id, universityName: ITU.name } }
const NEW_ID = '12121212-1212-4121-8121-121212121212'
const PENDING: Club = {
  id: NEW_ID,
  name: 'ITU Outdoor Club',
  university: ITU,
  description: 'Weekend hikes and camping.',
  logoUrl: null,
  memberCount: 0,
  status: 'pending',
  createdAt: '2026-12-09T10:00:00+03:00',
  viewer: { role: 'none', membershipRequestStatus: null },
}

function setup(me: typeof USER, create?: Response) {
  startSignedIn()
  const sent: unknown[] = []
  stubApi({
    'GET /users/me': jsonResponse(me),
    'POST /clubs': (init) => {
      sent.push(JSON.parse(String(init?.body)))
      return (create ?? jsonResponse(PENDING, 201)).clone()
    },
    [`GET /clubs/${NEW_ID}`]: jsonResponse(PENDING),
  })
  return sent
}

async function fill(name: string, description: string) {
  await userEvent.type(screen.getByLabelText('Club name'), name)
  await userEvent.type(screen.getByLabelText(/Description/), description)
  await userEvent.click(screen.getByRole('button', { name: 'Send request' }))
}

describe('US-13: kulüp hesabı isteği', () => {
  it('US-13-S1: doğrulanmış öğrenci ad, üniversite ve açıklamayla ister; kulüp onaya kadar gizli', async () => {
    const sent = setup(VERIFIED)
    renderApp('/clubs/new')

    expect(await screen.findByText(ITU.name)).toBeInTheDocument()
    await fill('  ITU Outdoor Club ', 'Weekend hikes and camping.')

    expect(sent).toEqual([
      { name: 'ITU Outdoor Club', universityId: ITU.id, description: 'Weekend hikes and camping.' },
    ])
    expect(await screen.findByRole('heading', { name: 'ITU Outdoor Club' })).toBeInTheDocument()
    expect(screen.getByRole('note')).toHaveTextContent('Awaiting moderator approval')
  })

  it('US-13-S3: doğrulanmamış kullanıcı form yerine okul e-postası doğrulamasına yönlendirilir', async () => {
    const sent = setup(USER)
    renderApp('/clubs/new')

    expect(await screen.findByRole('heading', { name: 'Verification required' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Verify your school email' })).toHaveAttribute('href', '/profile/verify')
    expect(screen.queryByLabelText('Club name')).not.toBeInTheDocument()
    expect(sent).toEqual([])
  })

  it('US-13-S3: sunucu NOT_VERIFIED_STUDENT ile reddederse doğrulama açıklaması gösterilir', async () => {
    setup(
      VERIFIED,
      problem(403, 'NOT_VERIFIED_STUDENT', 'Verify your school email address before requesting a club account.'),
    )
    renderApp('/clubs/new')
    await screen.findByLabelText('Club name')

    await fill('ITU Outdoor Club', 'Weekend hikes and camping.')

    expect(await screen.findByRole('heading', { name: 'Verification required' })).toBeInTheDocument()
  })

  it('kısa ad ve açıklamada istek gönderilmez', async () => {
    const sent = setup(VERIFIED)
    renderApp('/clubs/new')
    await screen.findByLabelText('Club name')

    await fill('AB', 'Too short')

    expect(screen.getByText('Use at least 3 characters.')).toBeInTheDocument()
    expect(screen.getByText('Use at least 10 characters.')).toBeInTheDocument()
    expect(sent).toEqual([])
  })

  it('aynı adda kulüp varsa sunucunun mesajını gösterir (409)', async () => {
    setup(
      VERIFIED,
      problem(409, 'ALREADY_EXISTS', 'A club with this name already exists or is awaiting approval at this university.'),
    )
    renderApp('/clubs/new')
    await screen.findByLabelText('Club name')

    await fill('ITU Outdoor Club', 'Weekend hikes and camping.')

    expect(await screen.findByRole('alert')).toHaveTextContent('A club with this name already exists')
  })

  it('giriş yapmamış kullanıcı girişe yönlendirilir', async () => {
    renderApp('/clubs/new')

    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
  })
})
