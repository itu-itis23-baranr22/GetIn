import { act, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { CurrentUser } from '@/lib/auth-api'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

const REQUEST = 'POST /users/me/student-verification'
const ITU = { universityId: 'u1', universityName: 'Istanbul Technical University' }

function setup(user: CurrentUser = USER, extra: Parameters<typeof stubApi>[0] = {}) {
  startSignedIn()
  return stubApi({ 'GET /users/me': jsonResponse(user), ...extra })
}

async function send(email: string) {
  // Oturum doğrulanırken sayfa yükleniyor durumundadır; form gelene kadar beklenir.
  await userEvent.type(await screen.findByLabelText('University email'), email)
  await userEvent.click(screen.getByRole('button', { name: 'Send verification link' }))
}

describe('StudentVerificationPage', () => {
  it('profildeki bağlantıdan doğrulama ekranı açılır', async () => {
    setup()
    renderApp('/profile')

    await userEvent.click(await screen.findByRole('link', { name: 'Verify your student status' }))

    expect(await screen.findByRole('heading', { name: 'Verify your student status' })).toBeInTheDocument()
  })

  it('geçersiz e-postada istek göndermez', async () => {
    const fetchMock = setup()
    renderApp('/profile/verify')
    await screen.findByLabelText('University email')
    const before = fetchMock.mock.calls.length

    await send('not-an-email')

    expect(screen.getByText('Enter a valid email address.')).toBeInTheDocument()
    expect(fetchMock.mock.calls.length).toBe(before)
  })

  it('US-07-S1: linki gönderir, 24 saat geçerli olduğunu söyler ve profilde bekleyen durumu gösterir', async () => {
    const fetchMock = setup(USER, {
      [REQUEST]: jsonResponse(
        { email: 'ada@itu.edu.tr', expiresAt: '2999-01-01T10:00:00+03:00' },
        202,
      ),
    })
    renderApp('/profile/verify')

    await send('ada@itu.edu.tr')

    expect(await screen.findByRole('status')).toHaveTextContent(
      'We sent a link to ada@itu.edu.tr. It is valid for 24 hours.',
    )
    const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')!
    expect(JSON.parse(post[1]!.body as string)).toEqual({ email: 'ada@itu.edu.tr' })
    expect(screen.getByRole('button', { name: 'Send a new link' })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('link', { name: 'Back to profile' }))
    expect(
      await screen.findByText('Verification link sent to ada@itu.edu.tr. Check your inbox.'),
    ).toBeInTheDocument()
  })

  it('US-07-S2: tanınmayan alan adında hatayı gösterir, onay göstermez', async () => {
    setup(USER, {
      [REQUEST]: problem(
        422,
        'UNRECOGNISED_DOMAIN',
        'This is not a recognised university email address',
      ),
    })
    renderApp('/profile/verify')

    await send('ada@gmail.com')

    expect(
      await screen.findByText('This is not a recognised university email address'),
    ).toBeInTheDocument()
    expect(screen.queryByText(/We sent a link/)).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Send verification link' })).toBeEnabled()
  })

  it('adres başka hesapta doğrulanmışsa (409) mesajı gösterir', async () => {
    setup(USER, {
      [REQUEST]: problem(
        409,
        'STUDENT_EMAIL_ALREADY_USED',
        'This university email address is already verified for another account.',
      ),
    })
    renderApp('/profile/verify')

    await send('ada@itu.edu.tr')

    expect(await screen.findByText(/already verified for another account/)).toBeInTheDocument()
  })

  it('sunucu hatasında genel mesaj gösterir', async () => {
    setup(USER, { [REQUEST]: problem(500, 'INTERNAL_ERROR', 'Something went wrong on our side.') })
    renderApp('/profile/verify')

    await send('ada@itu.edu.tr')

    expect(await screen.findByRole('alert')).toHaveTextContent('Something went wrong on our side.')
  })

  it('bekleyen link varsa adresi önceden doldurur ve yeni link istemeye izin verir', async () => {
    setup({
      ...USER,
      pendingStudentVerification: { email: 'ada@itu.edu.tr', expiresAt: '2999-01-01T10:00:00+03:00' },
    })
    renderApp('/profile/verify')

    expect(await screen.findByLabelText('University email')).toHaveValue('ada@itu.edu.tr')
    expect(screen.getByRole('status')).toHaveTextContent('A link was sent to ada@itu.edu.tr')
    expect(screen.getByRole('button', { name: 'Send a new link' })).toBeInTheDocument()
  })

  it('doğrulanmış kullanıcıda form yerine durum gösterir', async () => {
    setup({ ...USER, verifiedStudent: ITU })
    renderApp('/profile/verify')

    expect(
      await screen.findByText('✓ You are a verified student of Istanbul Technical University.'),
    ).toBeInTheDocument()
    expect(screen.queryByLabelText('University email')).not.toBeInTheDocument()
  })

  it('giriş yapmamış kullanıcı girişe yönlendirilir', async () => {
    stubApi({})
    renderApp('/profile/verify')

    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
  })

  it('doğrulanmış kullanıcının profilinde rozet görünür', async () => {
    setup({ ...USER, verifiedStudent: ITU })
    renderApp('/profile')

    expect(
      await screen.findByText('✓ Verified student · Istanbul Technical University'),
    ).toBeInTheDocument()
    expect(screen.getByText('Verified at Istanbul Technical University')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Verify your student status' })).not.toBeInTheDocument()
  })
})

describe('ProfilePage bio durumu', () => {
  it('moderatör bio’yu kaldırdıysa bunu söyler', async () => {
    setup({ ...USER, bio: null, bioStatus: 'removed' })
    renderApp('/profile')

    expect(await screen.findByText('Your bio was removed by a moderator.')).toBeInTheDocument()
    expect(screen.queryByText('No bio yet.')).not.toBeInTheDocument()
  })

  it('düzenleme ekranında da bilgi verir', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse({ ...USER, bio: null, bioStatus: 'removed' }),
      'GET /categories': jsonResponse({ items: [] }),
    })
    renderApp('/profile/edit')

    expect(await screen.findByText(/previous bio was removed by a moderator/)).toBeInTheDocument()
  })

  it('bio yoksa ve kaldırılmadıysa "No bio yet." gösterir', async () => {
    setup()
    renderApp('/profile')

    expect(await screen.findByText('No bio yet.')).toBeInTheDocument()
  })
})

describe('geç gelen yanıtlar (oturum değişimi)', () => {
  it('önceki hesabın geç gelen doğrulama yanıtı sonraki hesabın profilini değiştirmez', async () => {
    const BOB = { ...USER, id: '99999999-9999-4999-8999-999999999999', email: 'bob@example.com', displayName: 'Bob Builder' }
    let answer!: (response: Response) => void
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [REQUEST]: () => new Promise<Response>((resolve) => (answer = resolve)),
      'POST /auth/logout': () => new Response(null, { status: 204 }),
      'POST /auth/login': jsonResponse({
        accessToken: 'bob-token',
        tokenType: 'bearer',
        expiresAt: '2999-01-01T00:00:00+03:00',
        user: BOB,
      }),
    })
    const router = renderApp('/profile/verify')

    // Ada link ister, yanıt gelmeden çıkış yapar; Bob giriş yapar.
    await send('ada@itu.edu.tr')
    await userEvent.click(await screen.findByRole('button', { name: 'Sign out' }))
    await router.navigate('/login')
    await userEvent.type(await screen.findByLabelText('Email'), 'bob@example.com')
    await userEvent.type(screen.getByLabelText('Password'), 'correct-horse')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('heading', { name: 'Bob Builder' })).toBeInTheDocument()

    // Ada'nın isteğinin yanıtı şimdi geliyor.
    await act(async () => {
      answer(jsonResponse({ email: 'ada@itu.edu.tr', expiresAt: '2999-01-01T10:00:00+03:00' }, 202))
    })

    expect(screen.getByRole('heading', { name: 'Bob Builder' })).toBeInTheDocument()
    expect(screen.queryByText(/ada@itu\.edu\.tr/)).not.toBeInTheDocument()
    expect(screen.getByText('Not verified yet')).toBeInTheDocument()
  })
})
