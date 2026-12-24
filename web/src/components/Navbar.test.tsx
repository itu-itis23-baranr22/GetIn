import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { jsonResponse, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

const NAVBAR = 'GET /notifications?unreadOnly=true&page=1&pageSize=1'
const page = (unreadCount: number) => ({ page: 1, pageSize: 1, totalItems: unreadCount, unreadCount, items: [] })

describe('Navbar (US-22)', () => {
  it('giriş yapmış kullanıcıya bildirim (okunmamış sayısıyla) ve "My activities" bağlantısı gösterir; "My listings" ve "My requests" menüde yok (#166)', async () => {
    startSignedIn()
    stubApi({ 'GET /users/me': jsonResponse(USER), [NAVBAR]: jsonResponse(page(3)) })
    renderApp('/profile')

    expect(await screen.findByRole('link', { name: 'Notifications 3 unread' })).toHaveAttribute(
      'href',
      '/notifications',
    )
    expect(screen.getByRole('link', { name: 'My activities' })).toHaveAttribute('href', '/my-activities')
    // PO kararı: iki sayfa "My activities" sayfasından açılır.
    const nav = screen.getByRole('navigation', { name: 'Main navigation' })
    expect(within(nav).queryByRole('link', { name: 'My requests' })).not.toBeInTheDocument()
    expect(within(nav).queryByRole('link', { name: 'My listings' })).not.toBeInTheDocument()
  })

  it('okunmamış yoksa sayı gösterilmez', async () => {
    startSignedIn()
    stubApi({ 'GET /users/me': jsonResponse(USER), [NAVBAR]: jsonResponse(page(0)) })
    renderApp('/profile')

    expect(await screen.findByRole('link', { name: 'Notifications' })).toBeInTheDocument()
  })

  it('bildirim bağlantısının adı görünen metni içerir; ayrı aria-label yoktur (WCAG 2.5.3, #54)', async () => {
    startSignedIn()
    stubApi({ 'GET /users/me': jsonResponse(USER), [NAVBAR]: jsonResponse(page(3)) })
    renderApp('/profile')

    const link = await screen.findByRole('link', { name: 'Notifications 3 unread' })
    expect(link).not.toHaveAttribute('aria-label')
    expect(link.textContent).toBe('Notifications 3 unread')
  })

  it('bulunulan sayfanın menü öğesi turuncudur ve aria-current alır; diğerleri, Create listing dahil, sade kalır', async () => {
    startSignedIn()
    stubApi({ 'GET /users/me': jsonResponse(USER), [NAVBAR]: jsonResponse(page(0)) })
    renderApp('/profile')

    const nav = await screen.findByRole('navigation', { name: 'Main navigation' })
    const profile = await within(nav).findByRole('link', { name: 'Profile' })
    expect(profile).toHaveAttribute('aria-current', 'page')
    expect(profile).toHaveClass('bg-primary')

    const create = within(nav).getByRole('link', { name: 'Create listing' })
    expect(create).not.toHaveAttribute('aria-current')
    expect(create).not.toHaveClass('bg-primary')
    expect(within(nav).getAllByRole('link').filter((link) => link.hasAttribute('aria-current'))).toEqual([profile])
  })

  it.each([
    ['/listings/new', 'Create listing'],
    ['/profile/edit', 'Profile'],
    ['/my-listings', 'My activities'],
    ['/notifications', 'Notifications'],
  ])('%s adresinde "%s" öğesi seçili görünür', async (path, name) => {
    startSignedIn()
    stubApi({ 'GET /users/me': jsonResponse(USER), [NAVBAR]: jsonResponse(page(0)) })
    renderApp(path)

    const nav = await screen.findByRole('navigation', { name: 'Main navigation' })
    expect(await within(nav).findByRole('link', { name })).toHaveAttribute('aria-current', 'page')
  })

  it('oturumlu kullanıcıda Discover sayfasında yalnızca Discover seçilidir', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [NAVBAR]: jsonResponse(page(0)),
      'GET /categories': jsonResponse({ items: [] }),
      'GET /listings': jsonResponse({ page: 1, pageSize: 20, totalItems: 0, items: [] }),
      'GET /recommendations': jsonResponse({ basis: 'interests', items: [] }),
    })
    renderApp('/discover')

    const nav = screen.getByRole('navigation', { name: 'Main navigation' })
    expect(await within(nav).findByRole('link', { name: 'Discover' })).toHaveAttribute('aria-current', 'page')
    expect(within(nav).getByRole('link', { name: 'Clubs' })).not.toHaveAttribute('aria-current')
  })

  // /login navbar'sız tam ekran sayfadır (LoginPage.test); diğer oturumsuz ekranlarda da
  // Discover ve Clubs bağlantıları gösterilmez.
  it.each(['/', '/discover', '/register', '/forgot-password'])(
    'oturumsuzken %s ekranında Discover ve Clubs bağlantıları gösterilmez',
    async (path) => {
      stubApi({
        'GET /categories': jsonResponse({ items: [] }),
        'GET /listings': jsonResponse({ page: 1, pageSize: 20, totalItems: 0, items: [] }),
      })
      renderApp(path)

      const nav = screen.getByRole('navigation', { name: 'Main navigation' })
      expect(await within(nav).findByRole('link', { name: 'Sign in' })).toBeInTheDocument()
      expect(within(nav).queryByRole('link', { name: 'Discover' })).not.toBeInTheDocument()
      expect(within(nav).queryByRole('link', { name: 'Clubs' })).not.toBeInTheDocument()
    },
  )

  it('yalnızca md ve üstünde yapışıktır; dar ekranda normal akıştadır', () => {
    stubApi({})
    renderApp('/')

    const header = screen.getByRole('navigation', { name: 'Main navigation' }).closest('header')!
    expect(header).toHaveClass('md:sticky')
    expect(header).not.toHaveClass('sticky')
  })

  it('dar ekranda açılır menü düğmesi erişilebilir durumları yönetir ve Escape ile kapanıp odağı döndürür', async () => {
    stubApi({})
    renderApp('/')

    const toggle = screen.getByRole('button', { name: 'Open navigation menu' })
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    const menuId = toggle.getAttribute('aria-controls')
    expect(menuId).toBeTruthy()
    const menu = document.getElementById(menuId!)!
    expect(menu).toHaveClass('hidden')

    await userEvent.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(toggle).toHaveAccessibleName('Close navigation menu')
    expect(menu).not.toHaveClass('hidden')

    await userEvent.keyboard('{Escape}')
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(toggle).toHaveFocus()
    expect(menu).toHaveClass('hidden')

    await userEvent.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    await userEvent.click(within(menu).getByRole('link', { name: 'Sign up' }))
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
  })

  it('ziyaretçide bu bağlantılar yoktur ve sayı istenmez', () => {
    const fetchMock = stubApi({})
    renderApp('/')

    expect(screen.queryByRole('link', { name: /Notifications/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'My requests' })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'My listings' })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'My activities' })).not.toBeInTheDocument()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('bildirimler sayfasında okundu işaretlenince sayı güncellenir', async () => {
    let unread = 2
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      [NAVBAR]: () => jsonResponse(page(unread)),
      'GET /notifications': () => jsonResponse({ page: 1, pageSize: 20, totalItems: 0, unreadCount: unread, items: [] }),
      'POST /notifications/read-all': () => {
        unread = 0
        return new Response(null, { status: 204 })
      },
    })
    renderApp('/notifications')
    expect(await screen.findByRole('link', { name: 'Notifications 2 unread' })).toBeInTheDocument()

    await userEvent.click(await screen.findByRole('button', { name: 'Mark all as read' }))

    expect(await screen.findByRole('link', { name: 'Notifications' })).toBeInTheDocument()
  })

  it('çıkış yapıp başka hesapla girilince önceki hesabın sayısı gösterilmez', async () => {
    let answerFirst!: (response: Response) => void
    let calls = 0
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      // İlk hesabın sayısı geç gelir.
      [NAVBAR]: () => {
        calls += 1
        return calls === 1 ? new Promise<Response>((resolve) => (answerFirst = resolve)) : jsonResponse(page(0))
      },
      'POST /auth/logout': () => new Response(null, { status: 204 }),
    })
    renderApp('/profile')
    await screen.findByRole('link', { name: 'Notifications' })

    await userEvent.click(screen.getAllByRole('button', { name: 'Sign out' })[0])
    await screen.findByRole('link', { name: 'Sign in' })
    answerFirst(jsonResponse(page(7)))

    expect(screen.queryByText('7')).not.toBeInTheDocument()
  })
})
