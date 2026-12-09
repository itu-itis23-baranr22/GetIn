import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { jsonResponse, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

const MODERATOR = { ...USER, isModerator: true }
const EMPTY_QUEUE = jsonResponse({ page: 1, pageSize: 20, totalItems: 0, items: [] })

describe('moderasyon rotası (FR-03)', () => {
  it('giriş yapmamış kullanıcıyı giriş sayfasına gönderir', async () => {
    renderApp('/moderation')

    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
  })

  it('moderatör olmayan kullanıcı "erişim yok" görür ve kuyruk istenmez', async () => {
    startSignedIn()
    // Kuyruk ucu tanımlı değil: istenirse stubApi testi düşürür.
    stubApi({ 'GET /users/me': jsonResponse(USER) })
    renderApp('/moderation/domains')

    expect(await screen.findByRole('heading', { name: 'Access denied' })).toBeInTheDocument()
    expect(screen.getByText('Only moderators can open this page.')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Moderation' })).not.toBeInTheDocument()
  })

  it('moderatör navbar’daki "Moderation" bağlantısıyla kuyruğa gider', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(MODERATOR),
      'GET /moderation/queue?status=open&page=1&pageSize=20': EMPTY_QUEUE,
    })
    renderApp('/')

    await userEvent.click(await screen.findByRole('link', { name: 'Moderation' }))

    expect(await screen.findByRole('heading', { name: 'Queue' })).toBeInTheDocument()
    expect(await screen.findByText('Nothing to review.')).toBeInTheDocument()
    const sections = screen.getByRole('navigation', { name: 'Moderation sections' })
    expect(sections).toHaveTextContent('QueueSuspended usersDomainsKeywordsAudit log')
  })
})
