import { act, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { PublicProfile } from '@/lib/auth-api'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

// Kabul senaryoları: tests/features/t15_moderation_panel.feature (US-29).

const OTHER_ID = '44444444-4444-4444-8444-444444444444'
const PROFILE: PublicProfile = {
  id: OTHER_ID,
  displayName: 'Grace Hopper',
  photoUrl: null,
  bio: null,
  interests: [],
  verifiedStudent: null,
  trust: { score: null, ratingCount: 0, isNewMember: true, oftenCancels: false },
  memberSince: '2026-10-05T10:00:00+03:00',
  isBlockedByMe: false,
}

function setup(report: Parameters<typeof stubApi>[0][string]) {
  startSignedIn()
  const sent: unknown[] = []
  stubApi({
    'GET /users/me': jsonResponse(USER),
    [`GET /users/${OTHER_ID}`]: jsonResponse(PROFILE),
    'POST /reports': (init) => {
      sent.push(JSON.parse(String(init?.body)))
      return typeof report === 'function' ? report(init) : report.clone()
    },
  })
  return sent
}

async function openDialog() {
  renderApp(`/users/${OTHER_ID}`)
  await userEvent.click(await screen.findByRole('button', { name: 'Report user' }))
  return screen.getByRole('dialog', { name: 'Report this user' })
}

const CREATED = jsonResponse({ id: 'r1', status: 'open', createdAt: '2026-12-09T10:00:00+03:00' }, 201)

describe('US-29: şikayet', () => {
  it('US-29-S1: kullanıcıyı neden ve açıklamayla şikayet eder', async () => {
    const sent = setup(CREATED)
    await openDialog()

    await userEvent.click(screen.getByLabelText('Harassment'))
    await userEvent.type(screen.getByLabelText(/Details/), '  Rude messages on the board.  ')
    await userEvent.click(screen.getByRole('button', { name: 'Send report' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Thank you. Moderators will review your report.')
    expect(sent).toEqual([
      { targetType: 'user', targetId: OTHER_ID, reason: 'harassment', comment: 'Rude messages on the board.' },
    ])
    await userEvent.click(screen.getByRole('button', { name: 'Close' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('US-29-S2: aynı hedefi yeniden şikayet edince şikayetin zaten alındığını söyler', async () => {
    setup(problem(409, 'ALREADY_EXISTS', 'Your report has already been received.'))
    await openDialog()

    await userEvent.click(screen.getByLabelText('Fake listing'))
    await userEvent.click(screen.getByRole('button', { name: 'Send report' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Your report has already been received.')
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('neden seçilmeden gönderilmez; açıklama isteğe bağlıdır ve boşsa null gider', async () => {
    const sent = setup(CREATED)
    await openDialog()

    await userEvent.click(screen.getByRole('button', { name: 'Send report' }))
    expect(screen.getByText('Choose a reason.')).toBeInTheDocument()
    expect(sent).toEqual([])

    await userEvent.click(screen.getByLabelText('Spam'))
    await userEvent.click(screen.getByRole('button', { name: 'Send report' }))
    await screen.findByRole('status')
    expect(sent).toEqual([{ targetType: 'user', targetId: OTHER_ID, reason: 'spam', comment: null }])
  })

  it('diğer hataları gösterir; vazgeçince diyalog kapanır ve yeniden açınca form sıfırdır', async () => {
    setup(problem(404, 'NOT_FOUND', 'This user does not exist.'))
    await openDialog()

    await userEvent.click(screen.getByLabelText('Other'))
    await userEvent.click(screen.getByRole('button', { name: 'Send report' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('This user does not exist.')

    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Report user' }))
    expect(screen.getByLabelText('Other')).not.toBeChecked()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('kapatılıp yeniden açılan diyalogda önceki isteğin geç gelen yanıtı yok sayılır', async () => {
    // İlk istek bekletilir; diyalog kapatılıp yeniden açıldıktan sonra yanıtlanır.
    const pending: ((response: Response) => void)[] = []
    const sent = setup(() => new Promise<Response>((resolve) => pending.push(resolve)))
    await openDialog()
    await userEvent.click(screen.getByLabelText('Spam'))
    await userEvent.click(screen.getByRole('button', { name: 'Send report' }))
    expect(screen.getByRole('button', { name: 'Send report' })).toBeDisabled()

    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    await userEvent.click(screen.getByRole('button', { name: 'Report user' }))
    pending[0]!(CREATED.clone())
    await act(() => Promise.resolve())

    // Yeni form olduğu gibi kalır: "Thank you" yok, düğme kilitli değil, seçim boş.
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Send report' })).toBeEnabled()
    expect(screen.getByLabelText('Spam')).not.toBeChecked()

    // Yeni açılıştaki istek normal sonuçlanır.
    await userEvent.click(screen.getByLabelText('Harassment'))
    await userEvent.click(screen.getByRole('button', { name: 'Send report' }))
    pending[1]!(CREATED.clone())
    expect(await screen.findByRole('status')).toHaveTextContent('Thank you. Moderators will review your report.')
    expect(sent.map((body) => (body as { reason: string }).reason)).toEqual(['spam', 'harassment'])
  })

  it('önceki isteğin geç gelen hatası da yeni formda gösterilmez', async () => {
    const pending: ((response: Response) => void)[] = []
    setup(() => new Promise<Response>((resolve) => pending.push(resolve)))
    await openDialog()
    await userEvent.click(screen.getByLabelText('Other'))
    await userEvent.click(screen.getByRole('button', { name: 'Send report' }))

    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    await userEvent.click(screen.getByRole('button', { name: 'Report user' }))
    pending[0]!(problem(404, 'NOT_FOUND', 'This user does not exist.'))
    await act(() => Promise.resolve())

    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('açıklama en fazla 500 karakterdir', async () => {
    setup(CREATED)
    await openDialog()

    expect(screen.getByLabelText(/Details/)).toHaveAttribute('maxLength', '500')
  })
})
