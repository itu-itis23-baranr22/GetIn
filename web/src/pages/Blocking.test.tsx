import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { PublicProfile } from '@/lib/auth-api'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

// US-40 (FR-38): başka bir kullanıcıyı engelleme ve engellediklerimi yönetme.

const OTHER_ID = '44444444-4444-4444-8444-444444444444'
const NEW_MEMBER = { score: null, ratingCount: 0, isNewMember: true, oftenCancels: false }

const PROFILE: PublicProfile = {
  id: OTHER_ID,
  displayName: 'Grace Hopper',
  photoUrl: null,
  bio: null,
  interests: [],
  verifiedStudent: null,
  trust: NEW_MEMBER,
  memberSince: '2026-10-05T10:00:00+03:00',
  isBlockedByMe: false,
}

const BLOCKS = `/users/me/blocks?page=1&pageSize=50`

function calls(fetchMock: ReturnType<typeof stubApi>, method: string, path: string): number {
  return fetchMock.mock.calls.filter(
    ([url, init]) => (init?.method ?? 'GET') === method && String(url).endsWith(`/api/v1${path}`),
  ).length
}

describe('Engelleme (US-40)', () => {
  it('onay sorduktan sonra engeller ve engeli kaldırabilir', async () => {
    startSignedIn()
    const fetchMock = stubApi({
      'GET /users/me': jsonResponse(USER),
      [`GET /users/${OTHER_ID}`]: jsonResponse(PROFILE),
      [`PUT /users/${OTHER_ID}/block`]: new Response(null, { status: 204 }),
      [`DELETE /users/${OTHER_ID}/block`]: new Response(null, { status: 204 }),
    })
    renderApp(`/users/${OTHER_ID}`)

    await userEvent.click(await screen.findByRole('button', { name: 'Block Grace Hopper' }))
    expect(screen.getByText(/neither of you can request to join/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(calls(fetchMock, 'PUT', `/users/${OTHER_ID}/block`)).toBe(0)

    await userEvent.click(screen.getByRole('button', { name: 'Block Grace Hopper' }))
    await userEvent.click(screen.getByRole('button', { name: 'Yes, block' }))

    expect(await screen.findByText('You blocked Grace Hopper.')).toBeInTheDocument()
    expect(calls(fetchMock, 'PUT', `/users/${OTHER_ID}/block`)).toBe(1)

    await userEvent.click(screen.getByRole('button', { name: 'Unblock' }))
    expect(await screen.findByRole('button', { name: 'Block Grace Hopper' })).toBeInTheDocument()
    expect(calls(fetchMock, 'DELETE', `/users/${OTHER_ID}/block`)).toBe(1)
  })

  it('engellenmiş kullanıcının profilinde bu durum gösterilir', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [`GET /users/${OTHER_ID}`]: jsonResponse({ ...PROFILE, isBlockedByMe: true }),
    })
    renderApp(`/users/${OTHER_ID}`)

    expect(await screen.findByText('You blocked Grace Hopper.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Block Grace Hopper' })).not.toBeInTheDocument()
  })

  it('hata olursa mesajı gösterir ve durumu değiştirmez', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [`GET /users/${OTHER_ID}`]: jsonResponse(PROFILE),
      [`PUT /users/${OTHER_ID}/block`]: problem(404, 'NOT_FOUND', 'This user does not exist.'),
    })
    renderApp(`/users/${OTHER_ID}`)

    await userEvent.click(await screen.findByRole('button', { name: 'Block Grace Hopper' }))
    await userEvent.click(screen.getByRole('button', { name: 'Yes, block' }))

    expect(await screen.findByText('This user does not exist.')).toBeInTheDocument()
    expect(screen.queryByText('You blocked Grace Hopper.')).not.toBeInTheDocument()
  })

  it('kendi profilimde engellediklerimi görür ve engeli kaldırırım', async () => {
    startSignedIn()
    const fetchMock = stubApi({
      'GET /users/me': jsonResponse(USER),
      [`GET ${BLOCKS}`]: jsonResponse({
        page: 1,
        pageSize: 50,
        totalItems: 1,
        items: [
          {
            id: OTHER_ID,
            displayName: 'Grace Hopper',
            photoUrl: null,
            verifiedStudent: null,
            trust: NEW_MEMBER,
          },
        ],
      }),
      [`DELETE /users/${OTHER_ID}/block`]: new Response(null, { status: 204 }),
    })
    renderApp('/profile')

    // Liste profil açılınca değil, istenince yüklenir.
    await userEvent.click(await screen.findByRole('button', { name: 'Blocked users' }))
    const section = await screen.findByRole('region', { name: 'Blocked users' })
    await within(section).findByRole('link', { name: 'Grace Hopper' })
    expect(within(section).getByRole('link', { name: 'Grace Hopper' })).toHaveAttribute(
      'href',
      `/users/${OTHER_ID}`,
    )
    await userEvent.click(within(section).getByRole('button', { name: 'Unblock Grace Hopper' }))

    expect(await within(section).findByText('You have not blocked anyone.')).toBeInTheDocument()
    expect(calls(fetchMock, 'DELETE', `/users/${OTHER_ID}/block`)).toBe(1)
  })

  it('profil açılınca engellenenler istenmez; kimse yoksa bunu söyler', async () => {
    startSignedIn()
    const fetchMock = stubApi({
      'GET /users/me': jsonResponse(USER),
      [`GET ${BLOCKS}`]: jsonResponse({ page: 1, pageSize: 50, totalItems: 0, items: [] }),
    })
    renderApp('/profile')

    expect(await screen.findByRole('link', { name: 'Edit profile' })).toBeInTheDocument()
    expect(calls(fetchMock, 'GET', BLOCKS)).toBe(0)

    await userEvent.click(screen.getByRole('button', { name: 'Blocked users' }))
    expect(await screen.findByText('You have not blocked anyone.')).toBeInTheDocument()
    expect(calls(fetchMock, 'GET', BLOCKS)).toBe(1)
  })
})
