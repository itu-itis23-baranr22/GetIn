import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { Club } from '@/lib/club-api'
import { jsonResponse, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

const ITU = { id: 'itu', name: 'Istanbul Technical University' }

function club(id: string, name: string, memberCount: number): Club {
  return {
    id,
    name,
    university: ITU,
    description: `${name} description.`,
    logoUrl: null,
    memberCount,
    status: 'active',
    createdAt: '2026-11-01T10:00:00+03:00',
    viewer: { role: 'none', membershipRequestStatus: null },
  }
}

const page = (items: Club[], totalItems = items.length, number = 1) =>
  jsonResponse({ page: number, pageSize: 20, totalItems, items })

describe('kulüp listesi (FR-17)', () => {
  it('ziyaretçi onaylı kulüpleri görür, kulüp sayfasına gider; "Request a club" görmez', async () => {
    stubApi({
      'GET /clubs?page=1&pageSize=20': page([club('c1', 'ITU Outdoor Club', 12), club('c2', 'Chess Club', 1)]),
    })
    renderApp('/clubs')

    const list = await screen.findByRole('list', { name: 'Clubs' })
    const [outdoor, chess] = within(list).getAllByRole('listitem')
    expect(within(outdoor!).getByRole('link', { name: 'ITU Outdoor Club' })).toHaveAttribute('href', '/clubs/c1')
    expect(outdoor).toHaveTextContent('Istanbul Technical University · 12 members')
    expect(chess).toHaveTextContent('1 member')
    expect(screen.queryByRole('link', { name: 'Request a club' })).not.toBeInTheDocument()
  })

  it('ada göre arar; sonuç yoksa söyler', async () => {
    const fetchMock = stubApi({
      'GET /clubs?page=1&pageSize=20': page([club('c1', 'ITU Outdoor Club', 12)]),
      'GET /clubs?page=1&pageSize=20&q=da%C4%9Fc%C4%B1l%C4%B1k': page([]),
    })
    renderApp('/clubs')
    await screen.findByRole('list', { name: 'Clubs' })

    await userEvent.type(screen.getByRole('textbox', { name: 'Search clubs' }), '  dağcılık ')
    await userEvent.click(screen.getByRole('button', { name: 'Search' }))

    expect(await screen.findByText('No clubs match “dağcılık”.')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('sayfalar arasında gezinir', async () => {
    stubApi({
      'GET /clubs?page=1&pageSize=20': page([club('c1', 'ITU Outdoor Club', 12)], 21),
      'GET /clubs?page=2&pageSize=20': page([club('c21', 'Last Club', 3)], 21, 2),
    })
    renderApp('/clubs')

    expect(await screen.findByText('Page 1 of 2')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Next' }))
    expect(await screen.findByRole('link', { name: 'Last Club' })).toBeInTheDocument()
  })

  it('giriş yapmış kullanıcı "Request a club" bağlantısını ve navbar’daki "Clubs" bağlantısını görür', async () => {
    startSignedIn()
    stubApi({ 'GET /users/me': jsonResponse(USER), 'GET /clubs?page=1&pageSize=20': page([]) })
    renderApp('/')

    await userEvent.click(screen.getByRole('link', { name: 'Clubs' }))

    expect(await screen.findByRole('heading', { name: 'Clubs' })).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: 'Request a club' })).toHaveAttribute('href', '/clubs/new')
    expect(await screen.findByText('No clubs yet.')).toBeInTheDocument()
  })
})
