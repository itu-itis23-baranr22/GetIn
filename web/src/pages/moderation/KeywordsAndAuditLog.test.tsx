import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { AuditEntry, Keyword } from '@/lib/moderation-api'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

const MODERATOR = { ...USER, isModerator: true }
const SPAM_WORD: Keyword = {
  id: 'k1',
  keyword: 'free money',
  category: 'spam',
  createdAt: '2026-12-01T09:00:00+03:00',
}

const keywordPage = (items: Keyword[]) => jsonResponse({ page: 1, pageSize: 50, totalItems: items.length, items })

describe('FR-46: moderasyon anahtar kelimeleri', () => {
  it('listeler, ekler ve kaldırır', async () => {
    startSignedIn()
    let items = [SPAM_WORD]
    const sent: unknown[] = []
    stubApi({
      'GET /users/me': jsonResponse(MODERATOR),
      'GET /moderation/keywords?page=1&pageSize=50': () => keywordPage(items),
      'POST /moderation/keywords': (init) => {
        const body = JSON.parse(String(init?.body)) as { keyword: string; category: Keyword['category'] }
        sent.push(body)
        items = [...items, { ...SPAM_WORD, id: 'k2', ...body }]
        return jsonResponse(items.at(-1), 201)
      },
      'DELETE /moderation/keywords/k1': () => {
        items = items.filter((item) => item.id !== 'k1')
        return new Response(null, { status: 204 })
      },
    })
    renderApp('/moderation/keywords')

    expect(await screen.findByText('free money')).toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('Keyword'), ' kill you ')
    await userEvent.selectOptions(screen.getByLabelText('Category'), 'dangerous')
    await userEvent.click(screen.getByRole('button', { name: 'Add keyword' }))
    expect(await screen.findByRole('status')).toHaveTextContent('“kill you” added.')
    expect(sent).toEqual([{ keyword: 'kill you', category: 'dangerous' }])
    expect(await screen.findByText('kill you')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Remove free money' }))
    expect(await screen.findByRole('status')).toHaveTextContent('“free money” removed.')
    expect(screen.queryByText('free money')).not.toBeInTheDocument()
  })

  it('kısa kelimeyi göndermez; listede olanı sunucunun mesajıyla bildirir', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(MODERATOR),
      'GET /moderation/keywords?page=1&pageSize=50': keywordPage([SPAM_WORD]),
      'POST /moderation/keywords': problem(409, 'ALREADY_EXISTS', 'This keyword is already listed.'),
    })
    renderApp('/moderation/keywords')
    await screen.findByText('free money')

    await userEvent.type(screen.getByLabelText('Keyword'), 'a')
    await userEvent.click(screen.getByRole('button', { name: 'Add keyword' }))
    expect(screen.getByText('Enter a word or phrase of at least 2 characters.')).toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('Keyword'), 'free money')
    await userEvent.click(screen.getByRole('button', { name: 'Add keyword' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('This keyword is already listed.')
  })
})

describe('NFR-20: işlem kaydı', () => {
  it('kararları salt okunur tabloda, sayfa sayfa gösterir', async () => {
    startSignedIn()
    const entry = (id: string, action: string, reason: string | null): AuditEntry => ({
      id,
      moderator: { id: USER.id, displayName: 'Ada Lovelace' },
      action,
      targetType: 'listing',
      targetId: 'l1',
      reason,
      createdAt: '2026-12-01T09:00:00+03:00',
    })
    stubApi({
      'GET /users/me': jsonResponse(MODERATOR),
      'GET /moderation/audit-log?page=1&pageSize=20': jsonResponse({
        page: 1,
        pageSize: 20,
        totalItems: 21,
        items: [entry('a1', 'remove', 'Spam listing.')],
      }),
      'GET /moderation/audit-log?page=2&pageSize=20': jsonResponse({
        page: 2,
        pageSize: 20,
        totalItems: 21,
        items: [entry('a2', 'dispute_accept', null)],
      }),
    })
    renderApp('/moderation/audit-log')

    expect(await screen.findByText('Spam listing.')).toBeInTheDocument()
    expect(screen.getByRole('row', { name: /Ada Lovelace remove listing Spam listing\./ })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /remove/i })).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Next' }))
    expect(await screen.findByText('dispute accept')).toBeInTheDocument()
    expect(screen.getByText('Page 2 of 2')).toBeInTheDocument()
  })

  it('#170: konuşma açma kaydı "view board" olarak görünür; uzun gerekçe sarılır', async () => {
    startSignedIn()
    const reason = `case 99999999-9999-4999-8999-999999999999 ${'long-unbroken-text'.repeat(12)}`
    stubApi({
      'GET /users/me': jsonResponse(MODERATOR),
      'GET /moderation/audit-log?page=1&pageSize=20': jsonResponse({
        page: 1,
        pageSize: 20,
        totalItems: 1,
        items: [
          {
            id: 'a3',
            moderator: { id: USER.id, displayName: 'Ada Lovelace' },
            action: 'view_board',
            targetType: 'listing',
            targetId: 'l1',
            reason,
            createdAt: '2026-12-01T09:00:00+03:00',
          },
        ],
      }),
    })
    renderApp('/moderation/audit-log')

    expect(await screen.findByRole('row', { name: /Ada Lovelace view board listing case 9999/ })).toBeInTheDocument()
    expect(screen.queryByText('view_board')).not.toBeInTheDocument()
    expect(screen.getByText(reason).className).toContain('[overflow-wrap:anywhere]')
  })
})
