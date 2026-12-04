import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { PublicProfile } from '@/lib/auth-api'
import { SESSION_STORAGE_KEY } from '@/lib/auth-storage'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

const OTHER_ID = '44444444-4444-4444-8444-444444444444'

const PROFILE: PublicProfile = {
  id: OTHER_ID,
  displayName: 'Grace Hopper',
  photoUrl: null,
  bio: 'Compiler person.',
  interests: [
    { categoryId: 'c1', categoryName: 'Hiking', experienceLevel: 'intermediate' },
    { categoryId: 'c2', categoryName: 'Chess', experienceLevel: 'advanced' },
  ],
  verifiedStudent: { universityId: 'u1', universityName: 'Istanbul Technical University' },
  trust: { score: 4.76, ratingCount: 12, isNewMember: false, oftenCancels: true },
  memberSince: '2026-10-05T10:00:00+03:00',
  isBlockedByMe: false,
}

function setup(extra: Parameters<typeof stubApi>[0]) {
  startSignedIn()
  return stubApi({ 'GET /users/me': jsonResponse(USER), ...extra })
}

describe('PublicProfilePage', () => {
  it('US-05-S1: ad, seviyeli ilgi alanları, rozet, güven puanı ve "Often cancels" gösterir', async () => {
    setup({ [`GET /users/${OTHER_ID}`]: jsonResponse(PROFILE) })
    renderApp(`/users/${OTHER_ID}`)

    expect(await screen.findByRole('heading', { name: 'Grace Hopper' })).toBeInTheDocument()
    expect(screen.getByText('Hiking · Intermediate')).toBeInTheDocument()
    expect(screen.getByText('Chess · Advanced')).toBeInTheDocument()
    expect(screen.getByText(/Verified student · Istanbul Technical University/)).toBeInTheDocument()
    expect(screen.getByText('4.8 / 5')).toBeInTheDocument()
    expect(screen.getByText('Often cancels')).toBeInTheDocument()
    expect(screen.getByText('Compiler person.')).toBeInTheDocument()
    expect(screen.getByText('Member since')).toBeInTheDocument()
  })

  it('US-05-S2: e-posta ve konum gösterilmez (yanıtta olsalar bile)', async () => {
    // Backend göndermez; sayfa sızan alanları da çizmemeli.
    setup({
      [`GET /users/${OTHER_ID}`]: jsonResponse({
        ...PROFILE,
        email: 'grace@secret.example',
        location: { latitude: 41.1, longitude: 29.0 },
      }),
    })
    renderApp(`/users/${OTHER_ID}`)

    await screen.findByRole('heading', { name: 'Grace Hopper' })
    expect(document.body).not.toHaveTextContent('grace@secret.example')
    expect(screen.queryByText(/location/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/41\.1/)).not.toBeInTheDocument()
  })

  it('puanı olmayan üyede "New member" gösterir, rozet yoktur; bio yoksa bölüm gizlenir', async () => {
    setup({
      [`GET /users/${OTHER_ID}`]: jsonResponse({
        ...PROFILE,
        bio: null,
        verifiedStudent: null,
        interests: [],
        trust: { score: null, ratingCount: 0, isNewMember: true, oftenCancels: false },
      }),
    })
    renderApp(`/users/${OTHER_ID}`)

    await screen.findByRole('heading', { name: 'Grace Hopper' })
    expect(screen.getByText('New member')).toBeInTheDocument()
    expect(screen.queryByText('null / 5')).not.toBeInTheDocument()
    expect(screen.queryByText('Often cancels')).not.toBeInTheDocument()
    expect(screen.queryByText('About')).not.toBeInTheDocument()
    expect(screen.queryByText(/Verified student/)).not.toBeInTheDocument()
    expect(screen.getByText('No interests added yet.')).toBeInTheDocument()
  })

  it('404’te "User not found" sayfasını gösterir', async () => {
    setup({ [`GET /users/${OTHER_ID}`]: problem(404, 'USER_NOT_FOUND', 'User not found') })
    renderApp(`/users/${OTHER_ID}`)

    expect(await screen.findByRole('heading', { name: 'User not found' })).toBeInTheDocument()
  })

  it('geçersiz biçimli kimlikte (422) de "User not found" gösterir', async () => {
    setup({ 'GET /users/abc': problem(422, 'VALIDATION_FAILED', 'Invalid id') })
    renderApp('/users/abc')

    expect(await screen.findByRole('heading', { name: 'User not found' })).toBeInTheDocument()
  })

  it('sunucu hatasında mesajı gösterir', async () => {
    setup({ [`GET /users/${OTHER_ID}`]: problem(500, 'INTERNAL_ERROR', 'Something broke.') })
    renderApp(`/users/${OTHER_ID}`)

    expect(await screen.findByRole('alert')).toHaveTextContent('Something broke.')
  })

  it('kendi kimliğine gidilirse /profile’a yönlendirir ve profili istemez', async () => {
    const fetchMock = setup({})
    const router = renderApp(`/users/${USER.id}`)

    expect(await screen.findByRole('link', { name: 'Edit profile' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/profile')
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes(`/users/${USER.id}`))).toBe(false)
  })

  it('US-05-S3: giriş yapmamış ziyaretçi girişe yönlenir, girişten sonra aynı profile döner', async () => {
    stubApi({
      [`GET /users/${OTHER_ID}`]: jsonResponse(PROFILE),
      'POST /auth/login': jsonResponse({
        accessToken: 'test-token',
        tokenType: 'bearer',
        expiresAt: '2999-01-01T00:00:00+03:00',
        user: USER,
      }),
    })
    const router = renderApp(`/users/${OTHER_ID}`)

    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull()

    await userEvent.type(screen.getByLabelText('Email'), 'ada@example.com')
    await userEvent.type(screen.getByLabelText('Password'), 'correct-horse')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('heading', { name: 'Grace Hopper' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe(`/users/${OTHER_ID}`)
  })
})

describe('Engelleme (US-40)', () => {
  it('onaydan sonra engeller, sonra engeli kaldırır', async () => {
    const fetchMock = setup({
      [`GET /users/${OTHER_ID}`]: jsonResponse(PROFILE),
      [`PUT /users/${OTHER_ID}/block`]: new Response(null, { status: 204 }),
      [`DELETE /users/${OTHER_ID}/block`]: new Response(null, { status: 204 }),
    })
    renderApp(`/users/${OTHER_ID}`)

    await userEvent.click(await screen.findByRole('button', { name: 'Block Grace Hopper' }))
    expect(screen.getByText(/Activities you already share are not affected/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Confirm block' }))

    expect(await screen.findByText(/You blocked Grace Hopper/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Unblock' }))
    expect(await screen.findByRole('button', { name: 'Block Grace Hopper' })).toBeInTheDocument()

    const methods = fetchMock.mock.calls
      .filter(([url]) => String(url).endsWith('/block'))
      .map(([, init]) => init?.method)
    expect(methods).toEqual(['PUT', 'DELETE'])
  })

  it('"Keep" engellemeden vazgeçer', async () => {
    setup({ [`GET /users/${OTHER_ID}`]: jsonResponse(PROFILE) })
    renderApp(`/users/${OTHER_ID}`)

    await userEvent.click(await screen.findByRole('button', { name: 'Block Grace Hopper' }))
    await userEvent.click(screen.getByRole('button', { name: 'Keep' }))
    expect(screen.getByRole('button', { name: 'Block Grace Hopper' })).toBeInTheDocument()
  })

  it('engellenmiş profilde engeli kaldırma düğmesi görünür', async () => {
    setup({ [`GET /users/${OTHER_ID}`]: jsonResponse({ ...PROFILE, isBlockedByMe: true }) })
    renderApp(`/users/${OTHER_ID}`)

    expect(await screen.findByRole('button', { name: 'Unblock' })).toBeInTheDocument()
  })

  it('profilde güven puanı ve puan sayısı görünür (US-25)', async () => {
    setup({ [`GET /users/${OTHER_ID}`]: jsonResponse(PROFILE) })
    renderApp(`/users/${OTHER_ID}`)

    expect(await screen.findByText('(12 ratings)')).toBeInTheDocument()
  })

  it('kendi profilinde engellediklerini görür ve engeli kaldırır', async () => {
    const fetchMock = setup({
      'GET /users/me/blocks?pageSize=100': jsonResponse({
        page: 1,
        pageSize: 100,
        totalItems: 1,
        items: [
          {
            id: OTHER_ID,
            displayName: 'Grace Hopper',
            photoUrl: null,
            verifiedStudent: null,
            trust: PROFILE.trust,
          },
        ],
      }),
      [`DELETE /users/${OTHER_ID}/block`]: new Response(null, { status: 204 }),
    })
    renderApp('/profile')

    await userEvent.click(await screen.findByRole('button', { name: 'Show blocked people' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Unblock Grace Hopper' }))

    expect(await screen.findByText('You have not blocked anyone.')).toBeInTheDocument()
    expect(
      fetchMock.mock.calls.some(
        ([url, init]) => init?.method === 'DELETE' && String(url).endsWith(`/users/${OTHER_ID}/block`),
      ),
    ).toBe(true)
  })
})
