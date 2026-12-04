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

  it('ilk isteğin geç gelen yanıtı, daha yeni bir adrese istenen linki geri almaz', async () => {
    let calls = 0
    let answerFirst!: (response: Response) => void
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [REQUEST]: () => {
        calls += 1
        if (calls === 1) return new Promise<Response>((resolve) => (answerFirst = resolve))
        return jsonResponse({ email: 'second@itu.edu.tr', expiresAt: '2999-01-01T10:05:00+03:00' }, 202)
      },
    })
    const router = renderApp('/profile/verify')

    // İlk adres için istek bekliyor; kullanıcı profile dönüp başka bir adres için yeniden istiyor.
    await send('first@itu.edu.tr')
    await router.navigate('/profile')
    await screen.findByRole('heading', { name: 'Ada Lovelace' })
    await router.navigate('/profile/verify')
    await screen.findByRole('heading', { name: 'Verify your student status' })
    await send('second@itu.edu.tr')
    expect(await screen.findByRole('status')).toHaveTextContent('We sent a link to second@itu.edu.tr')

    // İlk isteğin yanıtı en son geliyor.
    await act(async () => {
      answerFirst(jsonResponse({ email: 'first@itu.edu.tr', expiresAt: '2999-01-01T10:00:00+03:00' }, 202))
    })
    await router.navigate('/profile')

    expect(
      await screen.findByText('Verification link sent to second@itu.edu.tr. Check your inbox.'),
    ).toBeInTheDocument()
    expect(screen.queryByText(/first@itu\.edu\.tr/)).not.toBeInTheDocument()
  })

  it('önceki hesabın geç gelen 401 yanıtı yeni hesabın oturumunu kapatmaz', async () => {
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

    await send('ada@itu.edu.tr')
    await userEvent.click(await screen.findByRole('button', { name: 'Sign out' }))
    await router.navigate('/login')
    await userEvent.type(await screen.findByLabelText('Email'), 'bob@example.com')
    await userEvent.type(screen.getByLabelText('Password'), 'correct-horse')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('heading', { name: 'Bob Builder' })).toBeInTheDocument()

    // Ada'nın isteği, Bob giriş yaptıktan sonra 401 dönüyor.
    await act(async () => {
      answer(problem(401, 'UNAUTHENTICATED', 'Sign in again.'))
    })

    expect(screen.getByRole('heading', { name: 'Bob Builder' })).toBeInTheDocument()
    expect(JSON.parse(localStorage.getItem('getin-auth')!).token).toBe('bob-token')
    expect(screen.queryByRole('link', { name: 'Sign in' })).not.toBeInTheDocument()
  })

  it('hesap sunucuda zaten doğrulanmışsa (409) kullanıcı yenilenir ve doğrulanmış durum görünür', async () => {
    startSignedIn()
    let verified = false
    stubApi({
      'GET /users/me': () => jsonResponse(verified ? { ...USER, verifiedStudent: ITU } : USER),
      [REQUEST]: () => {
        verified = true // Başka sekmede doğrulandı.
        return problem(409, 'ALREADY_EXISTS', 'Your account is already verified.')
      },
    })
    renderApp('/profile/verify')

    await send('ada@itu.edu.tr')

    expect(
      await screen.findByText('✓ You are a verified student of Istanbul Technical University.'),
    ).toBeInTheDocument()
    expect(screen.queryByLabelText('University email')).not.toBeInTheDocument()
  })

  it('profilde bekleyen link varsa "Send a new link" bağlantısı doğrulama ekranına gider', async () => {
    setup({
      ...USER,
      pendingStudentVerification: { email: 'ada@itu.edu.tr', expiresAt: '2999-01-01T10:00:00+03:00' },
    })
    renderApp('/profile')

    expect(await screen.findByRole('link', { name: 'Send a new link' })).toHaveAttribute(
      'href',
      '/profile/verify',
    )
  })

  it('profil kaydının geç gelen yanıtı, bu arada gelen doğrulama durumunu ezmez', async () => {
    let answer!: (response: Response) => void
    let verified = false
    startSignedIn()
    stubApi({
      'GET /users/me': () => jsonResponse(verified ? { ...USER, verifiedStudent: ITU } : USER),
      'GET /categories': jsonResponse({ items: [] }),
      'PATCH /users/me': () => new Promise<Response>((resolve) => (answer = resolve)),
      'POST /student-verification/confirm': () => {
        verified = true
        return jsonResponse({ verifiedStudent: ITU, verifiedAt: '2026-12-04T10:00:00+03:00' })
      },
    })
    const router = renderApp('/profile/edit')

    // Ada bio'sunu kaydeder; yanıt gelmeden başka bir sekmedeki gibi doğrulama linki onaylanır.
    await userEvent.type(await screen.findByLabelText('Bio'), 'Hello')
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }))
    await router.navigate('/verify-student?token=tok-1')
    expect(await screen.findByRole('heading', { name: 'You are verified' })).toBeInTheDocument()
    await screen.findByRole('link', { name: 'Go to your profile' })

    // PATCH yanıtı, doğrulamadan önceki (rozetsiz) görüntüyle gelir.
    await act(async () => {
      answer(jsonResponse({ ...USER, bio: 'Hello' }))
    })
    await router.navigate('/profile')

    expect(await screen.findByText('Hello')).toBeInTheDocument()
    expect(
      screen.getByText('✓ Verified student · Istanbul Technical University'),
    ).toBeInTheDocument()
  })
})
