import { act, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

const CONFIRM = 'POST /student-verification/confirm'
const ITU = { universityId: 'u1', universityName: 'Istanbul Technical University' }
const OK = jsonResponse({ verifiedStudent: ITU, verifiedAt: '2026-12-04T10:00:00+03:00' })

describe('VerifyStudentPage', () => {
  it('US-07-S1: giriş yapmadan açılan linkte doğrulamayı onaylar', async () => {
    const fetchMock = stubApi({ [CONFIRM]: OK })
    renderApp('/verify-student?token=tok-1')

    expect(await screen.findByRole('heading', { name: 'You are verified' })).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent(
      'You are now a verified student of Istanbul Technical University.',
    )
    for (const link of screen.getAllByRole('link', { name: 'Sign in' })) {
      expect(link).toHaveAttribute('href', '/login')
    }
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(JSON.parse(fetchMock.mock.calls[0][1]!.body as string)).toEqual({ token: 'tok-1' })
  })

  it('US-07-S1: giriş yapmış kullanıcıda profil güncellenir ve rozet görünür', async () => {
    startSignedIn()
    let confirmed = false
    stubApi({
      'GET /users/me': () =>
        jsonResponse(confirmed ? { ...USER, verifiedStudent: ITU } : USER),
      [CONFIRM]: () => {
        confirmed = true
        return OK.clone()
      },
    })
    const router = renderApp('/verify-student?token=tok-1')

    expect(await screen.findByRole('heading', { name: 'You are verified' })).toBeInTheDocument()
    await screen.findByRole('link', { name: 'Go to your profile' })
    await router.navigate('/profile')

    expect(
      await screen.findByText('✓ Verified student · Istanbul Technical University'),
    ).toBeInTheDocument()
  })

  it('US-07-S3: süresi dolmuş linkte nedenini söyler ve yeni link bağlantısı verir', async () => {
    stubApi({
      [CONFIRM]: problem(400, 'VERIFICATION_TOKEN_INVALID', 'This link has expired or was already used.'),
    })
    renderApp('/verify-student?token=old')

    expect(await screen.findByRole('heading', { name: 'Link invalid' })).toBeInTheDocument()
    expect(screen.getByText(/expired, was already used, or a newer link was sent/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Request a new link' })).toHaveAttribute(
      'href',
      '/profile/verify',
    )
    expect(screen.queryByText(/verified student of/)).not.toBeInTheDocument()
  })

  it('US-07-S5: yeni link istendikten sonra eski link reddedilir, rozet verilmez', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [CONFIRM]: problem(400, 'VERIFICATION_TOKEN_INVALID', 'Link invalid'),
    })
    const router = renderApp('/verify-student?token=older')

    expect(await screen.findByRole('heading', { name: 'Link invalid' })).toBeInTheDocument()
    await router.navigate('/profile')
    expect(await screen.findByText('Not verified yet')).toBeInTheDocument()
    expect(screen.queryByText(/Verified student/)).not.toBeInTheDocument()
  })

  it('token yoksa "Link invalid" der ve istek göndermez', () => {
    const fetchMock = stubApi({})
    renderApp('/verify-student')

    expect(screen.getByRole('heading', { name: 'Link invalid' })).toBeInTheDocument()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('sunucu hatasında mesajı gösterir', async () => {
    stubApi({ [CONFIRM]: problem(500, 'INTERNAL_ERROR', 'Something broke.') })
    renderApp('/verify-student?token=tok-1')

    expect(await screen.findByRole('alert')).toHaveTextContent('Something broke.')
  })

  it('giriş yapmış kullanıcıda "Request a new link" korumalı doğrulama ekranına gider', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [CONFIRM]: problem(400, 'VERIFICATION_TOKEN_INVALID', 'Link invalid'),
    })
    const router = renderApp('/verify-student?token=old')
    await screen.findByRole('heading', { name: 'Link invalid' })

    await router.navigate('/profile/verify')

    expect(await screen.findByLabelText('University email')).toBeInTheDocument()
  })

  it('açılışta başlayan eski profil yanıtı, doğrulama sonrası güncel veriyi ezmez', async () => {
    startSignedIn()
    let calls = 0
    let staleAnswer!: (response: Response) => void
    stubApi({
      // 1. istek (sayfa açılışında): geç dönecek, doğrulanmamış eski veri.
      // 2. istek (onaydan sonraki yenileme): güncel, rozetli veri.
      'GET /users/me': () => {
        calls += 1
        if (calls === 1) return new Promise<Response>((resolve) => (staleAnswer = resolve))
        return jsonResponse({ ...USER, verifiedStudent: ITU })
      },
      [CONFIRM]: OK,
    })
    const router = renderApp('/verify-student?token=tok-1')

    expect(await screen.findByRole('heading', { name: 'You are verified' })).toBeInTheDocument()
    // İlk (eski) profil yanıtı şimdi geliyor.
    await act(async () => {
      staleAnswer(jsonResponse(USER))
    })
    await router.navigate('/profile')

    expect(
      await screen.findByText('✓ Verified student · Istanbul Technical University'),
    ).toBeInTheDocument()
    expect(screen.queryByText('Not verified yet')).not.toBeInTheDocument()
  })

  it('sayfa yeniden açılınca (geri tuşu) aynı token ikinci kez gönderilmez', async () => {
    let calls = 0
    const fetchMock = stubApi({
      // Gerçek backend gibi: token yalnızca bir kez kabul edilir.
      [CONFIRM]: () => {
        calls += 1
        return calls === 1
          ? OK.clone()
          : problem(400, 'VERIFICATION_TOKEN_INVALID', 'This link has expired or was already used.')
      },
    })
    const router = renderApp('/verify-student?token=tok-1')
    expect(await screen.findByRole('heading', { name: 'You are verified' })).toBeInTheDocument()

    await router.navigate('/')
    // Onay sayfası gerçekten kapanmış olsun (yoksa eski DOM'u yeniden açılmış sanırız).
    await screen.findByRole('heading', { level: 1, name: /together/ })
    await router.navigate('/verify-student?token=tok-1')

    expect(await screen.findByRole('heading', { name: 'You are verified' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Link invalid' })).not.toBeInTheDocument()
    const posts = fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST')
    expect(posts).toHaveLength(1)
  })

  it('profil yenilemesi takılsa bile onay mesajı hemen görünür', async () => {
    startSignedIn()
    let calls = 0
    stubApi({
      'GET /users/me': () => {
        calls += 1
        // 1. istek açılış doğrulaması; 2. istek (onaydan sonraki yenileme) hiç dönmez.
        return calls === 1 ? jsonResponse(USER) : new Promise<Response>(() => undefined)
      },
      [CONFIRM]: OK,
    })
    renderApp('/verify-student?token=tok-1')

    expect(await screen.findByRole('heading', { name: 'You are verified' })).toBeInTheDocument()
    expect(screen.getByText(/verified student of Istanbul Technical University/)).toBeInTheDocument()
  })

  it('geçici hatada "Try again" ile yeniden dener', async () => {
    let calls = 0
    const fetchMock = stubApi({
      [CONFIRM]: () => {
        calls += 1
        return calls === 1 ? problem(500, 'INTERNAL_ERROR', 'Something broke.') : OK.clone()
      },
    })
    renderApp('/verify-student?token=tok-1')

    expect(await screen.findByRole('alert')).toHaveTextContent('Something broke.')
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('heading', { name: 'You are verified' })).toBeInTheDocument()
    expect(fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(2)
  })
})
