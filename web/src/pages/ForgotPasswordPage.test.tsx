import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

const CONFIRMATION =
  'If an account exists for this address, we sent a link. It is valid for 1 hour.'

async function request(email: string) {
  await userEvent.type(screen.getByLabelText('Email'), email)
  await userEvent.click(screen.getByRole('button', { name: 'Send reset link' }))
}

describe('ForgotPasswordPage', () => {
  it('girişteki "Forgot password?" bağlantısı sayfayı açar', async () => {
    renderApp('/login')

    await userEvent.click(screen.getByRole('link', { name: 'Forgot password?' }))

    expect(await screen.findByRole('heading', { name: 'Reset your password' })).toBeInTheDocument()
  })

  it('geçersiz e-postada istek göndermez', async () => {
    const fetchMock = stubApi({})
    renderApp('/forgot-password')

    await request('not-an-email')

    expect(screen.getByText('Enter a valid email address.')).toBeInTheDocument()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('US-32-S3: kayıtlı ve kayıtsız adreste aynı onay mesajını gösterir', async () => {
    const fetchMock = stubApi({
      'POST /auth/password-reset/request': () => new Response(null, { status: 202 }),
    })

    renderApp('/forgot-password')
    await request('ada@example.com')
    const registered = (await screen.findByRole('status')).textContent
    expect(registered).toBe(CONFIRMATION)

    // Aynı sonuç, başka bir (kayıtsız) adres için de.
    document.body.innerHTML = ''
    renderApp('/forgot-password')
    await request('unknown@example.com')
    expect((await screen.findByRole('status')).textContent).toBe(registered)

    const bodies = fetchMock.mock.calls.map(([, init]) => JSON.parse(init!.body as string))
    expect(bodies).toEqual([{ email: 'ada@example.com' }, { email: 'unknown@example.com' }])
  })

  it('sunucu hatasında genel hata mesajı gösterir, onay göstermez', async () => {
    stubApi({
      'POST /auth/password-reset/request': problem(500, 'INTERNAL_ERROR', 'Something went wrong on our side.'),
    })
    renderApp('/forgot-password')

    await request('ada@example.com')

    expect(await screen.findByRole('alert')).toHaveTextContent('Something went wrong on our side.')
    expect(screen.queryByText(CONFIRMATION)).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Send reset link' })).toBeEnabled()
  })

  it('ağ hatasında sunucuya ulaşılamadığını söyler', async () => {
    stubApi({
      'POST /auth/password-reset/request': () => {
        throw new TypeError('Failed to fetch')
      },
    })
    renderApp('/forgot-password')

    await request('ada@example.com')

    expect(await screen.findByRole('alert')).toHaveTextContent('Could not reach the server')
  })

  it('giriş yapmış kullanıcı profile yönlendirilir', async () => {
    startSignedIn()
    stubApi({ 'GET /users/me': jsonResponse(USER) })
    const router = renderApp('/forgot-password')

    expect(await screen.findByRole('heading', { name: 'Ada Lovelace' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/profile')
  })
})
