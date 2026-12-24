import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { SESSION_STORAGE_KEY } from '@/lib/auth-storage'
import { jsonResponse, problem, renderApp, stubApi, TOKEN_RESPONSE } from '@/test/utils'

async function fillForm() {
  await userEvent.type(screen.getByLabelText('Email'), 'ada@example.com')
  await userEvent.type(screen.getByLabelText('Password'), 'correct-horse')
}

const submit = () => userEvent.click(screen.getByRole('button', { name: 'Sign in' }))

/** Giriş hatasından sonra kullanıcı hâlâ anonim: oturum yok, kayıt bağlantısı ve form yerinde. */
function expectStillSignedOut() {
  expect(localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull()
  expect(screen.getByRole('link', { name: 'Create new account' })).toBeInTheDocument()
  expect(screen.getByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Sign in' })).toBeEnabled()
}

describe('LoginPage', () => {
  it('tam ekran iki sütunlu düzen: navbar yok; ana sayfa ve kayıt bağlantıları var, keşif bağlantısı yok', async () => {
    stubApi({})
    renderApp('/login')

    expect(screen.getByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
    expect(screen.queryByRole('navigation', { name: 'Main navigation' })).not.toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'About GetIn' })).toBeInTheDocument()
    expect(screen.getByRole('main')).toContainElement(screen.getByRole('button', { name: 'Sign in' }))

    // Sol paneldeki ve dar ekrandaki logo ana sayfaya gider.
    for (const link of screen.getAllByRole('link', { name: 'GetIn home' })) {
      expect(link).toHaveAttribute('href', '/')
    }
    // Oturum açmadan Discover/Clubs ekranlarına yönlendirilmez.
    expect(screen.queryByRole('link', { name: 'Browse activities' })).not.toBeInTheDocument()
    expect(document.querySelector('a[href="/discover"], a[href="/clubs"]')).toBeNull()
    expect(screen.getByRole('link', { name: 'Create new account' })).toHaveAttribute('href', '/register')
    expect(screen.getByRole('link', { name: 'Forgot password?' })).toHaveAttribute('href', '/forgot-password')
  })

  it('etiketler alanın içinde durur ama alanlar hâlâ etiketleriyle bulunur', async () => {
    stubApi({})
    renderApp('/login')

    const email = screen.getByLabelText('Email')
    expect(email).toHaveAttribute('type', 'email')
    expect(email).toHaveAttribute('placeholder', ' ')
    await userEvent.type(email, 'ada@example.com')
    expect(email).toHaveValue('ada@example.com')
  })

  it('boş formda alan hatalarını gösterir ve istek göndermez', async () => {
    const fetchMock = stubApi({})
    renderApp('/login')

    await submit()

    expect(screen.getByText('Enter a valid email address.')).toBeInTheDocument()
    expect(screen.getByText('Enter your password.')).toBeInTheDocument()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('şifre göster/gizle düğmesi alan türünü değiştirir', async () => {
    renderApp('/login')
    const password = screen.getByLabelText('Password')
    expect(password).toHaveAttribute('type', 'password')

    await userEvent.click(screen.getByRole('button', { name: 'Show password' }))
    expect(password).toHaveAttribute('type', 'text')

    await userEvent.click(screen.getByRole('button', { name: 'Hide password' }))
    expect(password).toHaveAttribute('type', 'password')
  })

  it('giriş yapar, oturumu saklar ve profile geçer', async () => {
    const fetchMock = stubApi({ 'POST /auth/login': jsonResponse(TOKEN_RESPONSE) })
    renderApp('/login')

    await fillForm()
    await submit()

    expect(await screen.findByRole('heading', { name: 'Ada Lovelace' })).toBeInTheDocument()
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).not.toBeNull()
    const init = fetchMock.mock.calls[0][1]
    expect(JSON.parse(init!.body as string)).toEqual({
      email: 'ada@example.com',
      password: 'correct-horse',
    })
  })

  it('yanlış şifrede sunucunun mesajını gösterir ve oturum açmaz', async () => {
    stubApi({
      'POST /auth/login': problem(
        401,
        'INVALID_CREDENTIALS',
        'Email address or password is wrong',
      ),
    })
    renderApp('/login')

    await fillForm()
    await submit()

    expect(await screen.findByRole('alert')).toHaveTextContent('Email address or password is wrong')
    expectStillSignedOut()
  })

  it('çok fazla denemede (429) kilit mesajını gösterir', async () => {
    stubApi({
      'POST /auth/login': problem(
        429,
        'TOO_MANY_LOGIN_ATTEMPTS',
        'Too many attempts, please try again in 15 minutes',
      ),
    })
    renderApp('/login')

    await fillForm()
    await submit()

    expect(await screen.findByRole('alert')).toHaveTextContent('Too many attempts')
    expectStillSignedOut()
  })

  it('askıya alınmış hesapta (403) mesajı gösterir', async () => {
    stubApi({
      'POST /auth/login': problem(403, 'ACCOUNT_SUSPENDED', 'Your account has been banned.'),
    })
    renderApp('/login')

    await fillForm()
    await submit()

    expect(await screen.findByRole('alert')).toHaveTextContent('Your account has been banned.')
    expectStillSignedOut()
  })
})
