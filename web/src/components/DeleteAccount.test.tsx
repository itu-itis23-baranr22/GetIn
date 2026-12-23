import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { loadSession } from '@/lib/auth-storage'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

const DELETE = 'DELETE /users/me'

async function openPanel(extra: Parameters<typeof stubApi>[0] = {}) {
  startSignedIn()
  const fetchMock = stubApi({ 'GET /users/me': jsonResponse(USER), ...extra })
  const router = renderApp('/profile')
  await userEvent.click(await screen.findByRole('button', { name: 'Delete account' }))
  const deletions = () => fetchMock.mock.calls.filter(([, init]) => init?.method === 'DELETE')
  return { router, deletions }
}

const passwordField = () => screen.getByLabelText('Enter your password to confirm')
const confirm = () => userEvent.click(screen.getByRole('button', { name: 'Delete my account' }))

describe('DeleteAccount (US-06)', () => {
  it('silmeden önce sonuçları açıklar ve vazgeçince hiçbir istek atmaz', async () => {
    const { deletions } = await openPanel()

    const panel = screen.getByRole('region', { name: 'Delete account' })
    expect(panel).toHaveTextContent('This is permanent and cannot be undone.')
    expect(panel).toHaveTextContent('Your upcoming listings are cancelled')
    expect(panel).toHaveTextContent('shown as written by “Deleted user”')
    await userEvent.type(passwordField(), 'secret')
    await userEvent.click(within(panel).getByRole('button', { name: 'Keep my account' }))

    expect(panel).not.toBeInTheDocument()
    expect(deletions()).toHaveLength(0)
    // Yeniden açılınca yazılan şifre durmaz.
    await userEvent.click(screen.getByRole('button', { name: 'Delete account' }))
    expect(passwordField()).toHaveValue('')
  })

  it('şifre boşsa istek atmaz', async () => {
    const { deletions } = await openPanel()

    await confirm()

    expect(screen.getByText('Enter your password.')).toBeInTheDocument()
    expect(passwordField()).toHaveAttribute('aria-invalid', 'true')
    expect(deletions()).toHaveLength(0)
  })

  it('US-06-S1: şifreyle onaylanınca hesabı siler, oturumu kapatır ve ana sayfada bildirir', async () => {
    const { router, deletions } = await openPanel({ [DELETE]: new Response(null, { status: 204 }) })

    await userEvent.type(passwordField(), 'correct horse')
    await confirm()

    expect(await screen.findByText('Your account has been deleted.')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/')
    expect(screen.getByRole('link', { name: 'Join GetIn' })).toBeInTheDocument()
    expect(loadSession()).toBeNull()
    expect(deletions()).toHaveLength(1)
    expect(JSON.parse(deletions()[0]![1]!.body as string)).toEqual({ password: 'correct horse' })
  })

  it('yanlış şifrede hatayı alanda gösterir, oturum açık kalır ve yeniden denenebilir', async () => {
    const { router } = await openPanel({
      [DELETE]: problem(422, 'VALIDATION_FAILED', 'Some fields are invalid.', [
        { field: 'password', code: 'wrong_password', message: 'The password is wrong' },
      ]),
    })

    await userEvent.type(passwordField(), 'wrong')
    await confirm()

    expect(await screen.findByText('The password is wrong')).toBeInTheDocument()
    expect(passwordField()).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByRole('button', { name: 'Delete my account' })).toBeEnabled()
    expect(router.state.location.pathname).toBe('/profile')
    expect(loadSession()).not.toBeNull()
  })

  it('sunucu hatasında hesabın silindiğini söylemez, uyarı gösterir', async () => {
    const { router } = await openPanel({ [DELETE]: problem(500, 'INTERNAL_ERROR', 'Try again later.') })

    await userEvent.type(passwordField(), 'secret')
    await confirm()

    expect(await screen.findByRole('alert')).toHaveTextContent('Try again later.')
    expect(router.state.location.pathname).toBe('/profile')
    expect(loadSession()).not.toBeNull()
  })

  it('silme sürerken düğmeler kapalıdır, ikinci istek gitmez', async () => {
    let finish!: (response: Response) => void
    const { deletions } = await openPanel({
      [DELETE]: () => new Promise<Response>((resolve) => (finish = resolve)),
    })

    await userEvent.type(passwordField(), 'secret{Enter}')

    expect(await screen.findByRole('button', { name: 'Deleting…' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Keep my account' })).toBeDisabled()
    await userEvent.type(passwordField(), '{Enter}')
    expect(deletions()).toHaveLength(1)

    finish(new Response(null, { status: 204 }))
    await waitFor(() => expect(loadSession()).toBeNull())
  })

  it('silme sürerken başka sayfaya geçilirse oturum yine kapanır', async () => {
    let finish!: (response: Response) => void
    const { router } = await openPanel({
      [DELETE]: () => new Promise<Response>((resolve) => (finish = resolve)),
    })
    await userEvent.type(passwordField(), 'secret{Enter}')
    await act(() => router.navigate('/privacy'))
    await screen.findByRole('heading', { name: 'Privacy notice' })

    finish(new Response(null, { status: 204 }))

    expect(await screen.findByRole('link', { name: 'Sign in' })).toBeInTheDocument()
    expect(loadSession()).toBeNull()
    expect(router.state.location.pathname).toBe('/privacy')
  })

  it('oturum bu arada geçersizleştiyse girişe yönlendirir', async () => {
    await openPanel({ [DELETE]: problem(401, 'UNAUTHENTICATED', 'Sign in again.') })

    await userEvent.type(passwordField(), 'secret')
    await confirm()

    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
    expect(loadSession()).toBeNull()
  })
})
