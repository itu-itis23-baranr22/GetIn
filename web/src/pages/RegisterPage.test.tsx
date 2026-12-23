import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { SESSION_STORAGE_KEY } from '@/lib/auth-storage'
import { jsonResponse, problem, renderApp, stubApi, TOKEN_RESPONSE } from '@/test/utils'

async function fillForm({ password = 'correct-horse' }: { password?: string } = {}) {
  await userEvent.type(screen.getByLabelText('Name'), 'Ada Lovelace')
  await userEvent.type(screen.getByLabelText('Email'), 'ada@example.com')
  await userEvent.type(screen.getByLabelText('Password'), password)
  await userEvent.click(screen.getByLabelText('I am at least 18 years old'))
  await userEvent.click(screen.getByLabelText('I have read and accept the privacy notice'))
}

const submit = () => userEvent.click(screen.getByRole('button', { name: 'Sign up' }))

describe('RegisterPage', () => {
  it('boş formda alan hatalarını gösterir ve istek göndermez', async () => {
    const fetchMock = stubApi({})
    renderApp('/register')

    await submit()

    expect(screen.getByText('Enter your name.')).toBeInTheDocument()
    expect(screen.getByText('Enter a valid email address.')).toBeInTheDocument()
    expect(screen.getByText('Password must have at least 8 characters.')).toBeInTheDocument()
    expect(screen.getByText('You must be at least 18 years old to join GetIn.')).toBeInTheDocument()
    expect(
      screen.getByText('You must accept the privacy notice to create an account.'),
    ).toBeInTheDocument()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('şifre göster/gizle düğmesi kayıt formunda da çalışır', async () => {
    renderApp('/register')

    await userEvent.type(screen.getByLabelText('Password'), 'correct-horse')
    await userEvent.click(screen.getByRole('button', { name: 'Show password' }))

    expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'text')
    expect(screen.getByLabelText('Password')).toHaveValue('correct-horse')
  })

  it('72 byte’ı aşan şifreyi sunucuya göndermeden reddeder', async () => {
    const fetchMock = stubApi({})
    renderApp('/register')

    await fillForm({ password: 'ş'.repeat(40) }) // 80 byte
    await submit()

    expect(screen.getByText(/at most 72 bytes/)).toBeInTheDocument()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('hesabı oluşturur, oturumu saklar ve profile geçer', async () => {
    const fetchMock = stubApi({
      'POST /auth/register': jsonResponse(TOKEN_RESPONSE, 201),
    })
    renderApp('/register')

    await fillForm()
    await submit()

    expect(await screen.findByRole('heading', { name: 'Ada Lovelace' })).toBeInTheDocument()
    expect(JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!)).toMatchObject({
      token: 'test-token',
    })
    const init = fetchMock.mock.calls[0][1]
    expect(JSON.parse(init!.body as string)).toEqual({
      name: 'Ada Lovelace',
      email: 'ada@example.com',
      password: 'correct-horse',
      isAdult: true,
      privacyNoticeAccepted: true,
    })
  })

  it('e-posta zaten kayıtlıysa e-posta alanında gösterir', async () => {
    stubApi({
      'POST /auth/register': problem(
        409,
        'EMAIL_ALREADY_REGISTERED',
        'This email address is already in use',
      ),
    })
    renderApp('/register')

    await fillForm()
    await submit()

    expect(await screen.findByText('This email address is already in use')).toBeInTheDocument()
    expect(screen.getByLabelText('Email')).toBeInvalid()
  })

  it('sunucunun alan hatalarını ilgili alana yazar', async () => {
    stubApi({
      'POST /auth/register': problem(422, 'VALIDATION_FAILED', 'Some fields are invalid.', [
        { field: 'name', code: 'string_too_long', message: 'Name is too long' },
      ]),
    })
    renderApp('/register')

    await fillForm()
    await submit()

    expect(await screen.findByText('Name is too long')).toBeInTheDocument()
  })

  it('sunucuya ulaşılamazsa genel hata mesajı gösterir', async () => {
    stubApi({
      'POST /auth/register': () => {
        throw new TypeError('Failed to fetch')
      },
    })
    renderApp('/register')

    await fillForm()
    await submit()

    expect(await screen.findByRole('alert')).toHaveTextContent('Could not reach the server')
    expect(screen.getByRole('button', { name: 'Sign up' })).toBeEnabled()
  })
})

describe('RegisterPage privacy notice', () => {
  it('onay kutusundaki "privacy notice" bağlantısı yeni sekmede bildirimi açar', () => {
    renderApp('/register')

    const link = screen.getByRole('link', { name: 'privacy notice' })

    expect(link).toHaveAttribute('href', '/privacy')
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', expect.stringContaining('noopener'))
  })

  it('/privacy sayfası giriş yapmadan açılır', () => {
    renderApp('/privacy')

    expect(screen.getByRole('heading', { name: 'Privacy notice' })).toBeInTheDocument()
    expect(screen.getByText(/do not store your date of birth/)).toBeInTheDocument()
    expect(
      screen.getByText(
        'Moderators can read the messages of an activity board while they review a report or flagged content from that board.',
      ),
    ).toBeInTheDocument()
  })
})
