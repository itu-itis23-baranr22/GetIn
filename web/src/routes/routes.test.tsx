import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { getMe } from '@/lib/auth-api'
import { saveSession, SESSION_STORAGE_KEY } from '@/lib/auth-storage'
import { API_URL } from '@/lib/env'
import {
  jsonResponse,
  problem,
  renderApp,
  startSignedIn,
  stubApi,
  TOKEN_RESPONSE,
  USER,
} from '@/test/utils'

describe('routes (giriş yapmamış)', () => {
  it('ana sayfayı navbar ve footer ile birlikte gösterir', () => {
    renderApp('/')

    expect(screen.getByRole('navigation', { name: 'Main navigation' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('together')
    expect(screen.getByRole('contentinfo')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Sign up' })).toHaveAttribute('href', '/register')
  })

  it('navbar’dan giriş sayfasına gidilir', async () => {
    renderApp('/')

    await userEvent.click(screen.getByRole('link', { name: 'Sign in' }))

    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
  })

  it('bilinmeyen adreste 404 sayfasını gösterir', () => {
    renderApp('/yok-boyle-bir-sayfa')

    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
  })

  it('tema düğmesi koyudan açığa geçirir', async () => {
    renderApp('/')

    await userEvent.click(screen.getByRole('button', { name: 'Switch to light theme' }))

    expect(document.documentElement).toHaveClass('light')
    expect(screen.getByRole('button', { name: 'Switch to dark theme' })).toBeInTheDocument()
  })

  it('giriş gerektiren profil sayfası girişe yönlendirir', async () => {
    renderApp('/profile')

    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
  })

  it('girişten sonra istenen sayfaya dönülür', async () => {
    stubApi({
      'POST /auth/login': jsonResponse({
        accessToken: 'test-token',
        tokenType: 'bearer',
        expiresAt: '2999-01-01T00:00:00+03:00',
        user: USER,
      }),
    })
    renderApp('/profile')
    await screen.findByRole('heading', { name: 'Welcome back' })

    await userEvent.type(screen.getByLabelText('Email'), 'ada@example.com')
    await userEvent.type(screen.getByLabelText('Password'), 'correct-horse')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('heading', { name: 'Ada Lovelace' })).toBeInTheDocument()
  })
})

describe('routes (giriş yapmış)', () => {
  it('kayıtlı oturum doğrulanır; navbar profil ve çıkış gösterir', async () => {
    startSignedIn()
    stubApi({ 'GET /users/me': jsonResponse(USER) })
    renderApp('/profile')

    expect(await screen.findByRole('heading', { name: 'Ada Lovelace' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Profile' })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Sign in' })).not.toBeInTheDocument()
  })

  it('navbar’daki Profile bağlantısı kendi profile götürür', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      'GET /categories': jsonResponse({ items: [] }),
    })
    const router = renderApp('/profile/edit')
    await screen.findByRole('heading', { name: 'Edit profile' })

    await userEvent.click(screen.getByRole('link', { name: 'Profile' }))

    expect(await screen.findByRole('heading', { name: 'Ada Lovelace' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/profile')
  })

  it('istekler kayıtlı token ile Authorization başlığı taşır', async () => {
    startSignedIn()
    const fetchMock = stubApi({ 'GET /users/me': jsonResponse(USER) })
    renderApp('/profile')
    await screen.findByRole('heading', { name: 'Ada Lovelace' })

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe(`${API_URL}/api/v1/users/me`)
    expect(new Headers(init?.headers).get('Authorization')).toBe('Bearer test-token')
  })

  it('giriş yapmış kullanıcı giriş sayfasından profile yönlendirilir', async () => {
    startSignedIn()
    stubApi({ 'GET /users/me': jsonResponse(USER) })
    renderApp('/login')

    expect(await screen.findByRole('heading', { name: 'Ada Lovelace' })).toBeInTheDocument()
  })

  it('süresi dolmuş token (401) oturumu temizler ve girişe yönlendirir', async () => {
    startSignedIn()
    stubApi({ 'GET /users/me': problem(401, 'UNAUTHENTICATED', 'Sign in required') })
    renderApp('/profile')

    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull()
  })

  it('askıya alınmış hesabın kayıtlı oturumu (403) temizlenir ve girişe yönlendirilir', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': problem(403, 'ACCOUNT_SUSPENDED', 'Your account has been banned.'),
    })
    renderApp('/profile')

    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull()
  })

  it('ilgi alanları kategori adı ve seviyesiyle listelenir', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse({
        ...USER,
        interests: [
          { categoryId: 'c1', categoryName: 'Football', experienceLevel: 'beginner' },
          { categoryId: 'c2', categoryName: 'Chess', experienceLevel: 'advanced' },
        ],
      }),
    })
    renderApp('/profile')

    expect(await screen.findByText('Football · Beginner')).toBeInTheDocument()
    expect(screen.getByText('Chess · Advanced')).toBeInTheDocument()
  })

  it('sayfa açıkken süresi dolan token: istek token’sız gider, 401 oturumu kapatır ve girişe yönlendirir', async () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    const start = Date.now()
    saveSession({ token: 'test-token', expiresAt: new Date(start + 60 * 60_000).toISOString() })
    let calls = 0
    const fetchMock = stubApi({
      'GET /users/me': () =>
        ++calls === 1 ? jsonResponse(USER) : problem(401, 'UNAUTHENTICATED', 'Sign in to continue.'),
    })
    renderApp('/profile')
    await screen.findByRole('heading', { name: 'Ada Lovelace' })

    vi.setSystemTime(start + 2 * 60 * 60_000) // token sayfa açıkken doldu
    await act(async () => {
      await getMe().catch(() => undefined)
    })

    // İstek URL'ye göre bulunur (navbar'ın bildirim isteği de araya girebilir).
    const init = fetchMock.mock.calls.filter(([url]) => String(url).endsWith('/users/me'))[1][1]
    expect(new Headers(init?.headers).has('Authorization')).toBe(false)
    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull()
    expect(screen.getByRole('link', { name: 'Create new account' })).toBeInTheDocument()
  })

  it('token süresi dolduğu anda, istek beklemeden oturum kapanır', async () => {
    vi.useFakeTimers({ toFake: ['Date', 'setTimeout', 'clearTimeout'] })
    saveSession({ token: 'test-token', expiresAt: new Date(Date.now() + 60_000).toISOString() })
    stubApi({ 'GET /users/me': jsonResponse(USER) })
    renderApp('/profile')
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0)
    })
    expect(screen.getByRole('heading', { name: 'Ada Lovelace' })).toBeInTheDocument()

    await act(async () => {
      await vi.advanceTimersByTimeAsync(61_000)
    })

    expect(screen.getByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull()
  })

  it('localStorage yazılamıyorsa da giriş yapılır ve sonraki isteklere Authorization eklenir', async () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('Depolama kapalı', 'QuotaExceededError')
    })
    const fetchMock = stubApi({
      'POST /auth/login': jsonResponse(TOKEN_RESPONSE),
      'POST /auth/logout': new Response(null, { status: 204 }),
    })
    renderApp('/login')

    await userEvent.type(screen.getByLabelText('Email'), 'ada@example.com')
    await userEvent.type(screen.getByLabelText('Password'), 'correct-horse')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('heading', { name: 'Ada Lovelace' })).toBeInTheDocument()
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull()

    await userEvent.click(screen.getAllByRole('button', { name: 'Sign out' })[0])

    // İstek URL'ye göre bulunur (navbar'ın bildirim isteği de araya girebilir).
    const logout = () => fetchMock.mock.calls.filter(([url]) => String(url).endsWith('/auth/logout'))
    await waitFor(() => expect(logout()).toHaveLength(1))
    expect(new Headers(logout()[0][1]?.headers).get('Authorization')).toBe('Bearer test-token')
  })

  it('puan yokken (score null) profilde "null" görünmez', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse({
        ...USER,
        trust: { score: null, ratingCount: 0, isNewMember: false, oftenCancels: false },
      }),
    })
    renderApp('/profile')

    expect(await screen.findByText('New member')).toBeInTheDocument()
    expect(screen.queryByText(/null/i)).not.toBeInTheDocument()
  })

  it('güven puanı tek ondalığa yuvarlanarak gösterilir', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse({
        ...USER,
        trust: { score: 4.84, ratingCount: 12, isNewMember: false, oftenCancels: false },
      }),
    })
    renderApp('/profile')

    expect(await screen.findByText('4.8 / 5')).toBeInTheDocument()
  })

  it('çıkış yapınca oturum silinir ve ana sayfaya dönülür', async () => {
    startSignedIn()
    const fetchMock = stubApi({
      'GET /users/me': jsonResponse(USER),
      'POST /auth/logout': new Response(null, { status: 204 }),
    })
    const router = renderApp('/profile')
    await screen.findByRole('heading', { name: 'Ada Lovelace' })

    await userEvent.click(screen.getAllByRole('button', { name: 'Sign out' })[0])

    expect(await screen.findByRole('link', { name: 'Sign in' })).toBeInTheDocument()
    // Korumalı sayfadan çıkışta ProtectedRoute'un /login yönlendirmesi ana sayfayı ezmez.
    expect(router.state.location.pathname).toBe('/')
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull()
    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining('/auth/logout'), expect.anything()),
    )
  })

  it('profil sayfasındaki "Sign out" da ana sayfaya döner (giriş sayfasında kalmaz)', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      'POST /auth/logout': new Response(null, { status: 204 }),
    })
    const router = renderApp('/profile')
    await screen.findByRole('heading', { name: 'Ada Lovelace' })

    const main = screen.getByRole('main')
    await userEvent.click(within(main).getByRole('button', { name: 'Sign out' }))

    expect(await screen.findByRole('link', { name: 'Sign in' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/')
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull()
  })

  it('doğrulanmış öğrenci rozeti profilde görünür', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse({
        ...USER,
        verifiedStudent: { universityId: 'u1', universityName: 'Istanbul Technical University' },
      }),
    })
    renderApp('/profile')

    expect(
      await screen.findByText('Verified student · Istanbul Technical University'),
    ).toBeInTheDocument()
  })
})
