import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { SuspendedUser } from '@/lib/moderation-api'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

// Kabul senaryosu: tests/features/t15_moderation_panel.feature (US-31-S4, FR-50.3).

const MODERATOR = { ...USER, isModerator: true }
const KAAN: SuspendedUser = {
  user: { id: 'kaan', displayName: 'Kaan Spammer' },
  status: 'suspended',
  until: '2026-12-16T09:00:00+03:00',
  reason: 'Repeated spam.',
  decidedBy: { id: USER.id, displayName: 'Ada Lovelace' },
  decidedAt: '2026-12-09T09:00:00+03:00',
}
const MERT: SuspendedUser = {
  user: { id: 'mert', displayName: 'Mert Banned' },
  status: 'banned',
  until: null,
  reason: 'Threats.',
  decidedBy: null,
  decidedAt: '2026-12-08T09:00:00+03:00',
}

const LIST = 'GET /moderation/suspensions?page=1&pageSize=20'
const pageOf = (items: SuspendedUser[], totalItems = items.length, page = 1) =>
  jsonResponse({ page, pageSize: 20, totalItems, items })

async function openPage() {
  renderApp('/moderation/suspended')
  return screen.findByRole('list', { name: 'Suspended users' })
}

const rows = (list: HTMLElement) => within(list).getAllByRole('listitem')

describe('US-31-S4: askıdaki kullanıcılar', () => {
  it('askıdaki ve yasaklı kullanıcıları süre, neden ve karar verenle gösterir', async () => {
    startSignedIn()
    stubApi({ 'GET /users/me': jsonResponse(MODERATOR), [LIST]: pageOf([KAAN, MERT]) })

    const [kaan, mert] = rows(await openPage())

    expect(within(kaan!).getByRole('link', { name: 'Kaan Spammer' })).toHaveAttribute('href', '/users/kaan')
    expect(kaan).toHaveTextContent('Suspended')
    expect(kaan).toHaveTextContent('until 16 Dec 2026, 09:00')
    expect(kaan).toHaveTextContent('Reason: Repeated spam.')
    expect(kaan).toHaveTextContent('Decided by Ada Lovelace · 9 Dec 2026, 09:00')
    expect(mert).toHaveTextContent('Banned')
    expect(mert).toHaveTextContent('permanently')
    expect(mert).toHaveTextContent('Decided by a former moderator')
  })

  it('US-31-S4: onay adımından sonra hesabı geri açar; kullanıcı listeden çıkar', async () => {
    startSignedIn()
    let items = [KAAN, MERT]
    const calls: string[] = []
    stubApi({
      'GET /users/me': jsonResponse(MODERATOR),
      [LIST]: () => pageOf(items),
      'DELETE /moderation/users/kaan/suspension': () => {
        calls.push('delete')
        items = [MERT]
        return new Response(null, { status: 204 })
      },
    })
    const list = await openPage()

    await userEvent.click(within(rows(list)[0]!).getByRole('button', { name: 'Reinstate Kaan Spammer' }))
    expect(calls).toEqual([]) // onaydan önce istek yok
    expect(screen.getByText('Reinstate Kaan Spammer? They can sign in again right away.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Confirm reinstatement' }))

    expect(await screen.findByRole('status')).toHaveTextContent(
      'Kaan Spammer’s account was reinstated. They can sign in again.',
    )
    expect(calls).toEqual(['delete'])
    expect(await screen.findByRole('link', { name: 'Mert Banned' })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Kaan Spammer' })).not.toBeInTheDocument()
  })

  it('vazgeçince istek gönderilmez', async () => {
    startSignedIn()
    stubApi({ 'GET /users/me': jsonResponse(MODERATOR), [LIST]: pageOf([KAAN]) })
    await openPage()

    await userEvent.click(screen.getByRole('button', { name: 'Reinstate Kaan Spammer' }))
    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))

    expect(screen.getByRole('button', { name: 'Reinstate Kaan Spammer' })).toBeInTheDocument()
  })

  it('geri açma başarısız olursa sunucunun mesajını gösterir', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(MODERATOR),
      [LIST]: pageOf([KAAN]),
      'DELETE /moderation/users/kaan/suspension': problem(404, 'NOT_FOUND', 'This user does not exist.'),
    })
    await openPage()

    await userEvent.click(screen.getByRole('button', { name: 'Reinstate Kaan Spammer' }))
    await userEvent.click(screen.getByRole('button', { name: 'Confirm reinstatement' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('This user does not exist.')
  })

  it('boş listeyi ve sayfalamayı gösterir', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(MODERATOR),
      [LIST]: pageOf([KAAN], 21),
      'GET /moderation/suspensions?page=2&pageSize=20': pageOf([], 21, 2),
    })
    await openPage()

    expect(screen.getByText('Page 1 of 2')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Next' }))
    expect(await screen.findByText('No suspended or banned accounts.')).toBeInTheDocument()
  })
})
