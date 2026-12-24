import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { SESSION_STORAGE_KEY } from '@/lib/auth-storage'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, TOKEN_RESPONSE, USER } from '@/test/utils'

const CONFIRM = 'POST /auth/password-reset/confirm'

async function fill(newPassword: string, confirm = newPassword) {
  await userEvent.type(screen.getByLabelText('New password'), newPassword)
  await userEvent.type(screen.getByLabelText('Repeat new password'), confirm)
}

const submit = () => userEvent.click(screen.getByRole('button', { name: 'Change password' }))

describe('ResetPasswordPage', () => {
  it('token yoksa "Link invalid" der ve yeni link isteme bağlantısı verir', async () => {
    renderApp('/reset-password')

    expect(screen.getByRole('heading', { name: 'Link invalid' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Request a new link' })).toHaveAttribute(
      'href',
      '/forgot-password',
    )
    expect(screen.queryByLabelText('New password')).not.toBeInTheDocument()
  })

  it('şifre kurallarını uygular ve istek göndermez', async () => {
    const fetchMock = stubApi({})
    renderApp('/reset-password?token=abc')

    await fill('short')
    await submit()
    expect(screen.getByText('Password must have at least 8 characters.')).toBeInTheDocument()

    await userEvent.clear(screen.getByLabelText('New password'))
    await userEvent.type(screen.getByLabelText('New password'), 'ş'.repeat(37))
    await submit()
    expect(screen.getByText(/at most 72 bytes/)).toBeInTheDocument()

    await userEvent.clear(screen.getByLabelText('New password'))
    await userEvent.type(screen.getByLabelText('New password'), 'correct-horse')
    await submit()
    expect(screen.getByText('Passwords do not match.')).toBeInTheDocument()

    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('göster/gizle düğmeleri şifre alanlarında çalışır', async () => {
    renderApp('/reset-password?token=abc')

    await userEvent.click(screen.getAllByRole('button', { name: 'Show password' })[0])

    expect(screen.getByLabelText('New password')).toHaveAttribute('type', 'text')
    expect(screen.getByLabelText('Repeat new password')).toHaveAttribute('type', 'password')
  })

  it('US-32-S1: yeni şifreyi gönderir ve girişe mesajla yönlendirir', async () => {
    const fetchMock = stubApi({ [CONFIRM]: () => new Response(null, { status: 204 }) })
    const router = renderApp('/reset-password?token=tok-123')

    await fill('new-secret-pw')
    await submit()

    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/login')
    expect(screen.getByRole('status')).toHaveTextContent(
      'Password changed, sign in with your new password.',
    )
    expect(JSON.parse(fetchMock.mock.calls[0][1]!.body as string)).toEqual({
      token: 'tok-123',
      newPassword: 'new-secret-pw',
    })
  })

  it('açık oturum varsa temizler (sunucu tüm oturumları kapattı)', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [CONFIRM]: () => new Response(null, { status: 204 }),
    })
    renderApp('/reset-password?token=tok-123')
    // Oturum doğrulanırken sayfa zaten erişilebilir (GuestRoute/ProtectedRoute altında değil).
    await screen.findByLabelText('New password')

    await fill('new-secret-pw')
    await submit()

    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull()
    expect(screen.getByRole('link', { name: 'Create new account' })).toBeInTheDocument()
  })

  it('US-32-S2: kullanılmış ya da süresi dolmuş linkte nedenini söyler ve yeni link bağlantısı verir', async () => {
    stubApi({ [CONFIRM]: problem(400, 'RESET_TOKEN_INVALID', 'Link invalid') })
    renderApp('/reset-password?token=old')

    await fill('new-secret-pw')
    await submit()

    expect(await screen.findByRole('heading', { name: 'Link invalid' })).toBeInTheDocument()
    expect(screen.getByText(/already been used or has expired/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Request a new link' })).toHaveAttribute(
      'href',
      '/forgot-password',
    )
  })

  it('oturum açık kullanıcıya da açıktır ve link hatasında oturum bozulmaz', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [CONFIRM]: problem(400, 'RESET_TOKEN_INVALID', 'Link invalid'),
    })
    const router = renderApp('/reset-password?token=old')
    await screen.findByLabelText('New password')

    await fill('new-secret-pw')
    await submit()

    expect(await screen.findByRole('heading', { name: 'Link invalid' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/reset-password')
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).not.toBeNull()
  })

  it('422 alan hatasını şifre alanında gösterir', async () => {
    stubApi({
      [CONFIRM]: problem(422, 'VALIDATION_FAILED', 'Check the highlighted fields.', [
        { field: 'newPassword', code: 'too_short', message: 'Password must have at least 8 characters.' },
      ]),
    })
    renderApp('/reset-password?token=abc')

    await fill('longenough1')
    await submit()

    expect(
      await screen.findByText('Password must have at least 8 characters.'),
    ).toBeInTheDocument()
  })

  it('diğer hatalarda genel mesajı gösterir ve formda kalır', async () => {
    stubApi({ [CONFIRM]: problem(500, 'INTERNAL_ERROR', 'Something went wrong on our side.') })
    const router = renderApp('/reset-password?token=abc')

    await fill('new-secret-pw')
    await submit()

    expect(await screen.findByRole('alert')).toHaveTextContent('Something went wrong on our side.')
    expect(router.state.location.pathname).toBe('/reset-password')
    expect(screen.getByRole('button', { name: 'Change password' })).toBeEnabled()
  })

  it('sıfırlamadan sonra yeni şifreyle giriş yapılabilir', async () => {
    stubApi({
      [CONFIRM]: () => new Response(null, { status: 204 }),
      'POST /auth/login': jsonResponse(TOKEN_RESPONSE),
    })
    renderApp('/reset-password?token=abc')
    await fill('new-secret-pw')
    await submit()

    await userEvent.type(await screen.findByLabelText('Email'), 'ada@example.com')
    await userEvent.type(screen.getByLabelText('Password'), 'new-secret-pw')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('heading', { name: 'Ada Lovelace' })).toBeInTheDocument()
  })
})
