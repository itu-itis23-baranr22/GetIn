import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { Club } from '@/lib/club-api'
import { jsonResponse, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

const ITU = { id: 'itu', name: 'Istanbul Technical University' }

function club(id: string, name: string, memberCount: number, viewer: Partial<Club['viewer']> = {}): Club {
  return {
    id,
    name,
    university: ITU,
    description: `${name} description.`,
    logoUrl: null,
    memberCount,
    status: 'active',
    createdAt: '2026-11-01T10:00:00+03:00',
    viewer: { role: 'none', membershipRequestStatus: null, ...viewer },
  }
}

const MINE = 'GET /users/me/clubs?page=1&pageSize=100'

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

  it('ada göre arar, sorguyu URL’ye yazar; sonuç yoksa söyler', async () => {
    const fetchMock = stubApi({
      'GET /clubs?page=1&pageSize=20': page([club('c1', 'ITU Outdoor Club', 12)]),
      'GET /clubs?page=1&pageSize=20&q=da%C4%9Fc%C4%B1l%C4%B1k': page([]),
    })
    const router = renderApp('/clubs')
    await screen.findByRole('list', { name: 'Clubs' })

    await userEvent.type(screen.getByRole('textbox', { name: 'Search clubs' }), '  dağcılık ')
    await userEvent.click(screen.getByRole('button', { name: 'Search' }))

    expect(await screen.findByText('No clubs match “dağcılık”.')).toBeInTheDocument()
    expect(router.state.location.search).toBe('?q=da%C4%9Fc%C4%B1l%C4%B1k')
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('sayfalar arasında gezinir, sayfayı URL’ye yazar ve sayfa başına kaydırır', async () => {
    const scrollTo = vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined)
    try {
      stubApi({
        'GET /clubs?page=1&pageSize=20': page([club('c1', 'ITU Outdoor Club', 12)], 21),
        'GET /clubs?page=2&pageSize=20': page([club('c21', 'Last Club', 3)], 21, 2),
      })
      const router = renderApp('/clubs')

      expect(await screen.findByText('Page 1 of 2')).toBeInTheDocument()
      scrollTo.mockClear()
      await userEvent.click(screen.getByRole('button', { name: 'Next' }))
      expect(await screen.findByRole('link', { name: 'Last Club' })).toBeInTheDocument()
      expect(router.state.location.search).toBe('?page=2')
      expect(scrollTo).toHaveBeenCalledWith(0, 0)
    } finally {
      scrollTo.mockRestore()
    }
  })

  it('URL’deki arama ve sayfa numarasıyla açılır; kart açıklaması iki satırla sınırlı kalır', async () => {
    stubApi({
      'GET /clubs?page=2&pageSize=20&q=bisiklet': page([club('c2', 'İTÜ Bisiklet Kulübü', 24)], 25, 2),
    })
    renderApp('/clubs?q=bisiklet&page=2')

    expect(await screen.findByRole('link', { name: 'İTÜ Bisiklet Kulübü' })).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Search clubs' })).toHaveValue('bisiklet')
    expect(screen.getByText('Page 2 of 2')).toBeInTheDocument()

    const card = screen.getByRole('link', { name: 'İTÜ Bisiklet Kulübü' }).closest('li')!
    expect(card).toHaveClass('content-start')
    const desc = within(card).getByText('İTÜ Bisiklet Kulübü description.')
    expect(desc).toHaveClass('line-clamp-2', 'self-start', 'max-h-10')
  })

  it('giriş yapmış kullanıcı "Request a club" bağlantısını ve navbar’daki "Clubs" bağlantısını görür', async () => {
    startSignedIn()
    stubApi({ 'GET /users/me': jsonResponse(USER), [MINE]: page([]), 'GET /clubs?page=1&pageSize=20': page([]) })
    renderApp('/')

    await userEvent.click(await screen.findByRole('link', { name: 'Clubs' }))

    expect(await screen.findByRole('heading', { name: 'Clubs' })).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: 'Request a club' })).toHaveAttribute('href', '/clubs/new')
    expect(await screen.findByText('No clubs yet.')).toBeInTheDocument()
  })

  it('giriş yapmış kullanıcı önce kendi kulüplerini, altında katılabileceklerini görür', async () => {
    startSignedIn()
    const aikido = club('c1', 'Aikido Club', 5, { role: 'admin' })
    const chess = club('c2', 'Chess Club', 2, { role: 'member' })
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [MINE]: page([aikido, chess]),
      'GET /clubs?page=1&pageSize=20': page([
        aikido,
        chess,
        club('c3', 'Dance Club', 9),
        club('c4', 'Film Club', 4, { membershipRequestStatus: 'pending' }),
      ]),
      'GET /clubs?page=1&pageSize=20&q=chess': page([chess]),
    })
    renderApp('/clubs')

    const mine = within(await screen.findByRole('list', { name: 'My clubs' })).getAllByRole('listitem')
    const others = within(await screen.findByRole('list', { name: 'Clubs you can join' })).getAllByRole('listitem')
    expect(mine).toHaveLength(2)
    expect(mine[0]).toHaveTextContent('Aikido ClubAdministrator')
    expect(mine[1]).toHaveTextContent('Chess ClubMember')
    expect(others).toHaveLength(2)
    expect(others[0]).toHaveTextContent('Dance Club')
    expect(others[1]).toHaveTextContent('Film ClubRequest pending')

    // Arama bütün kulüplerde yapılır; bölümler yerine tek sonuç listesi gelir.
    await userEvent.type(screen.getByRole('textbox', { name: 'Search clubs' }), 'chess')
    await userEvent.click(screen.getByRole('button', { name: 'Search' }))
    const results = await screen.findByRole('list', { name: 'Clubs' })
    expect(within(results).getByRole('listitem')).toHaveTextContent('Chess ClubMember')
    expect(screen.queryByRole('heading', { name: 'My clubs' })).not.toBeInTheDocument()
  })

  it('üyeliği olmayan ve her kulübe üye olan kullanıcıya boş durumları söyler', async () => {
    startSignedIn()
    const only = club('c1', 'Aikido Club', 5, { role: 'member' })
    let mine: Club[] = []
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [MINE]: () => page(mine),
      'GET /clubs?page=1&pageSize=20': () => page([only]),
    })
    renderApp('/clubs')
    expect(await screen.findByText('You are not a member of a club yet.')).toBeInTheDocument()

    mine = [only]
    renderApp('/clubs')
    expect(await screen.findByRole('list', { name: 'My clubs' })).toBeInTheDocument()
    expect((await screen.findAllByText('You are already a member of every club.')).length).toBeGreaterThan(0)
  })

  it('kendi kulüpleri yüklenemezse diğer liste yine görünür', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [MINE]: jsonResponse({ title: 'Error', status: 500, code: 'INTERNAL', detail: 'Try again.' }, 500),
      'GET /clubs?page=1&pageSize=20': page([club('c3', 'Dance Club', 9)]),
    })
    renderApp('/clubs')

    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: 'Dance Club' })).toBeInTheDocument()
  })
})
