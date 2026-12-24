import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthProvider } from '@/auth/AuthProvider'
import MessageBoard from '@/components/MessageBoard'
import { POLL_INTERVAL_MS } from '@/hooks/useMessageBoard'
import type { BoardMessage } from '@/lib/board-api'
import { API_PREFIX, API_URL } from '@/lib/env'
import { jsonResponse, problem, renderApp, startSignedIn, USER } from '@/test/utils'

// Kabul senaryoları: tests/features/t10_message_board.feature (US-23, US-37).

const LISTING_ID = '5b1d9a2e-0c3f-4b8e-a6d7-1e2f3a4b5c6d'
const BOARD = `/listings/${LISTING_ID}/board`
const DENIED = 'Only the organizer and approved participants can see the message board.'

const ME = { id: USER.id, displayName: USER.displayName }
const ECE = { id: 'ece', displayName: 'Ece Organizer' }
const MERT = { id: 'mert', displayName: 'Mert Participant' }

/** Sahte sunucu saati: her çağrıda 1 sn ilerler. Backend gibi mikrosaniyeli ve +03:00. */
let serverSeconds = 0
function serverTime(): string {
  serverSeconds += 1
  const time = new Date(Date.UTC(2026, 10, 28, 9, 0, serverSeconds)).toISOString().slice(0, 19)
  return `${time}.000123+03:00`
}

/** Silme süresi (#164, BOARD_DELETE_WINDOW_HOURS=3). */
const WINDOW_MS = 3 * 60 * 60 * 1000
const WINDOW_PASSED = 'You can delete a message only within 3 hours after sending it.'

/** app/api/routers/board.py'nin davranışı: `after`, `changedSince`, `syncedAt`, `limit`. */
class FakeBoard {
  stored: BoardMessage[] = []
  /** Mesajın gönderildiği an (istemci saatiyle); silme süresi buradan başlar. */
  sentAt = new Map<string, number>()
  role = 'participant'
  calls: { method: string; path: string; query: URLSearchParams }[] = []
  /** Bir istek için sahte yanıt; `undefined` dönerse normal davranış sürer. */
  intercept: (method: string, path: string, query: URLSearchParams) => Response | Promise<Response> | undefined =
    () => undefined
  viewer = ME

  add(
    body: string,
    author: { id: string; displayName: string } | null = MERT,
    extra: Partial<BoardMessage> = {},
    sentAgoMs = 0,
  ) {
    const now = serverTime()
    const message: BoardMessage = {
      id: `m${this.stored.length + 1}`,
      author,
      body,
      moderationStatus: 'visible',
      deleted: false,
      createdAt: now,
      updatedAt: now,
      canDelete: false,
      deletableUntil: null,
      ...extra,
    }
    this.stored.push(message)
    this.sentAt.set(message.id, Date.now() - sentAgoMs)
    return message
  }

  /** board_service.deletion_rights: organizatör süresiz, yazar süre içinde silebilir. */
  private rights(message: BoardMessage): Pick<BoardMessage, 'canDelete' | 'deletableUntil'> {
    const organizer = this.role === 'organizer'
    if (message.deleted || (message.author?.id !== this.viewer.id && !organizer)) {
      return { canDelete: false, deletableUntil: null }
    }
    if (organizer) return { canDelete: true, deletableUntil: null }
    const until = this.sentAt.get(message.id)! + WINDOW_MS
    if (Date.now() >= until) return { canDelete: false, deletableUntil: null }
    return { canDelete: true, deletableUntil: new Date(until).toISOString() }
  }

  change(message: BoardMessage, patch: Partial<BoardMessage>) {
    const index = this.stored.findIndex((item) => item.id === message.id)
    this.stored[index] = { ...this.stored[index]!, ...patch, updatedAt: serverTime() }
  }

  remove(message: BoardMessage) {
    this.change(message, { deleted: true })
  }

  /** service.body_for: incelemedekini yalnızca yazarı, kaldırılanı kimse görmez. */
  private out(message: BoardMessage): BoardMessage {
    const own = message.author?.id === this.viewer.id
    const readable =
      !message.deleted &&
      (message.moderationStatus === 'visible' || (message.moderationStatus === 'under_review' && own))
    return { ...message, body: readable ? message.body : null, ...this.rights(message) }
  }

  private list(query: URLSearchParams) {
    const limit = Number(query.get('limit') ?? 50)
    const syncedAt = serverTime()
    const since = query.get('changedSince')
    if (since !== null) {
      const items = this.stored
        .filter((m) => Date.parse(m.updatedAt) >= Date.parse(since) && m.updatedAt > m.createdAt)
        .sort((a, b) => (a.updatedAt < b.updatedAt ? -1 : 1))
        .slice(0, limit)
      return { items: items.map((m) => this.out(m)), nextCursor: null, syncedAt }
    }
    const after = query.get('after')
    const start = after === null ? 0 : this.stored.findIndex((m) => m.id === after) + 1
    const found = this.stored.slice(start).filter((m) => !m.deleted)
    const items = found.slice(0, limit)
    return {
      items: items.map((m) => this.out(m)),
      nextCursor: found.length > limit ? items.at(-1)!.id : null,
      syncedAt,
    }
  }

  private async respond(method: string, path: string, query: URLSearchParams, init?: RequestInit): Promise<Response> {
    if (path === '/users/me') return jsonResponse(USER)
    if (path === `/listings/${LISTING_ID}`) {
      return jsonResponse({ id: LISTING_ID, title: 'Forest hike', organizer: ECE, viewer: { role: this.role } })
    }
    const messages = `/listings/${LISTING_ID}/messages`
    if (path === messages && method === 'GET') return jsonResponse(this.list(query))
    if (path === messages && method === 'POST') {
      const { body } = JSON.parse(init!.body as string) as { body: string }
      return jsonResponse(this.out(this.add(body, this.viewer)), 201)
    }
    if (path.startsWith(`${messages}/`) && method === 'DELETE') {
      const message = this.stored.find((m) => m.id === path.split('/').at(-1) && !m.deleted)
      if (!message) return problem(404, 'NOT_FOUND', 'This message does not exist.')
      if (message.author?.id !== this.viewer.id && this.role !== 'organizer') {
        return problem(403, 'FORBIDDEN', 'You can only delete your own messages.')
      }
      if (!this.rights(message).canDelete) return problem(403, 'DELETE_WINDOW_PASSED', WINDOW_PASSED)
      this.remove(message)
      return new Response(null, { status: 204 })
    }
    throw new Error(`Beklenmeyen istek: ${method} ${path}`)
  }

  fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input))
    if (!String(input).startsWith(`${API_URL}${API_PREFIX}/`)) throw new Error(`Önek eksik: ${url}`)
    const path = url.pathname.slice(new URL(`${API_URL}${API_PREFIX}`).pathname.length)
    const method = init?.method ?? 'GET'
    this.calls.push({ method, path, query: url.searchParams })
    return (await this.intercept(method, path, url.searchParams)) ?? this.respond(method, path, url.searchParams, init)
  }

  messageGets() {
    return this.calls.filter((call) => call.method === 'GET' && call.path.endsWith('/messages'))
  }
}

let board: FakeBoard
let user: ReturnType<typeof userEvent.setup>

function setHidden(hidden: boolean) {
  Object.defineProperty(document, 'hidden', { configurable: true, get: () => hidden })
  document.dispatchEvent(new Event('visibilitychange'))
}

beforeEach(() => {
  serverSeconds = 0
  vi.useFakeTimers({ shouldAdvanceTime: true })
  user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
  board = new FakeBoard()
  vi.stubGlobal('fetch', vi.fn(board.fetch))
  startSignedIn()
})

afterEach(() => {
  Reflect.deleteProperty(document, 'hidden')
})

async function openBoard() {
  const router = renderApp(BOARD)
  await screen.findByRole('heading', { name: 'Forest hike' })
  return router
}

const poll = () => act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS))
const rows = () => screen.queryAllByRole('listitem')
const row = (body: string) => screen.getByText(body).closest('li')!
const deleteIn = (body: string) => within(row(body)).queryByRole('button', { name: /delete/i })
const write = (text: string) => user.type(screen.getByLabelText('Write a message'), text)
const send = () => user.click(screen.getByRole('button', { name: 'Send' }))

describe('US-23: mesaj panosu', () => {
  it('US-23-S1: mesajları yazar ve zamanla, eskiden yeniye listeler', async () => {
    board.add('Please bring water.', ECE)
    board.add('I will be there.', MERT)
    board.add('From a deleted account', null)
    board.add('Looking forward to it.', ME)
    await openBoard()

    expect(rows().map((item) => item.textContent)).toEqual([
      expect.stringContaining('Please bring water.'),
      expect.stringContaining('I will be there.'),
      expect.stringContaining('From a deleted account'),
      expect.stringContaining('Looking forward to it.'),
    ])
    expect(row('Please bring water.')).toHaveTextContent('Ece Organizer · Organizer')
    expect(row('I will be there.')).not.toHaveTextContent('· Organizer')
    expect(row('From a deleted account')).toHaveTextContent('Deleted user')
    expect(row('Looking forward to it.')).toHaveTextContent('You')
    expect(row('I will be there.').querySelector('time')).toHaveTextContent('28 Nov, 09:00')
  })

  it('yazar adı açık profile bağlanır; silinmiş kullanıcıda bağlantı olmaz', async () => {
    board.add('I will be there.', MERT)
    board.add('From a deleted account', null)
    const router = await openBoard()

    expect(within(row('From a deleted account')).queryByRole('link')).toBeNull()
    await user.click(within(row('I will be there.')).getByRole('link', { name: 'Mert Participant' }))
    expect(router.state.location.pathname).toBe('/users/mert')
  })

  it('kendi adıma tıklayınca /profile açılır', async () => {
    board.add('Looking forward to it.', ME)
    const router = await openBoard()

    await user.click(within(row('Looking forward to it.')).getByRole('link', { name: 'You' }))
    expect(router.state.location.pathname).toBe('/profile')
  })

  it('US-23-S1: gönderilen mesaj yoklama beklemeden görünür ve alan boşalır', async () => {
    await openBoard()
    expect(screen.getByText('No messages yet.')).toBeInTheDocument()

    await write('  See you at 9!  ')
    await send()

    expect(await screen.findByText('See you at 9!')).toBeInTheDocument()
    expect(screen.getByLabelText('Write a message')).toHaveValue('')
    expect(board.stored[0]!.body).toBe('See you at 9!')
    await poll()
    expect(rows()).toHaveLength(1) // yoklama aynı mesajı ikinci kez eklemez
  })

  it('US-23-S1: başkasının mesajı 10 saniye dolmadan, sayfa yenilenmeden görünür', async () => {
    board.add('first')
    await openBoard()
    board.add('second')

    expect(POLL_INTERVAL_MS).toBeLessThan(10_000)
    await poll()

    expect(screen.getByText('second')).toBeInTheDocument()
    expect(rows()).toHaveLength(2)
    const [initial, after, changes] = board.messageGets()
    expect(initial!.query.get('after')).toBeNull()
    expect(after!.query.get('after')).toBe('m1')
    expect(changes!.query.get('changedSince')).not.toBeNull()
  })

  it('yalnızca pano açıldıktan sonra gelen mesajlar belirerek eklenir', async () => {
    board.add('Please bring water.', ECE)
    await openBoard()
    expect(row('Please bring water.')).not.toHaveClass('animate-enter')

    board.add('I will be there.', MERT)
    await poll()
    expect(row('I will be there.')).toHaveClass('animate-enter')
    expect(row('Please bring water.')).not.toHaveClass('animate-enter')
  })

  it('boş panoya gönderilen ilk mesaj da belirerek eklenir', async () => {
    await openBoard()
    await write('See you there!')
    await send()

    await screen.findByText('See you there!')
    expect(row('See you there!')).toHaveClass('animate-enter')
  })

  it('kendi mesajım imleci ilerletmez: benden önce yazılan mesaj kaybolmaz', async () => {
    board.add('first')
    await openBoard()
    board.add('written before mine')
    await write('mine')
    await send()
    await screen.findByText('mine')

    await poll()

    expect(rows().map((item) => item.querySelector('p')!.textContent)).toEqual([
      'first',
      'written before mine',
      'mine',
    ])
  })

  it('US-23-S2: onaylanmamış kullanıcıya erişim verilmez ve yoklama yapılmaz', async () => {
    board.role = 'applicant'
    board.intercept = (_method, path) =>
      path.endsWith('/messages') ? problem(403, 'BOARD_ACCESS_DENIED', 'Server text') : undefined
    renderApp(BOARD)

    expect(await screen.findByRole('alert')).toHaveTextContent(DENIED)
    expect(screen.queryByLabelText('Write a message')).not.toBeInTheDocument()
    const before = board.calls.length
    await poll()
    expect(board.calls).toHaveLength(before)
  })

  it('katılımcı çıkarılınca mesajlar ekrandan kalkar', async () => {
    board.add('secret plan')
    await openBoard()
    board.intercept = (_method, path) =>
      path.endsWith('/messages') ? problem(403, 'BOARD_ACCESS_DENIED', 'x') : undefined

    await poll()

    expect(screen.getByRole('alert')).toHaveTextContent(DENIED)
    expect(screen.queryByText('secret plan')).not.toBeInTheDocument()
  })

  it('üst üste işaretlenen mesajlarda çıkarılma nedenini gösterir ve yoklamayı durdurur', async () => {
    const reason =
      'Your message was rejected and you were removed from this activity after repeated flagged messages.'
    board.add('earlier')
    await openBoard()
    board.intercept = (method, path) =>
      method === 'POST' && path.endsWith('/messages')
        ? problem(403, 'REMOVED_FOR_FLAGGED_MESSAGES', reason)
        : undefined

    await write('spam again')
    await send()

    expect(await screen.findByRole('alert')).toHaveTextContent(reason)
    expect(screen.queryByText('earlier')).not.toBeInTheDocument()
    const before = board.calls.length
    await poll()
    expect(board.calls).toHaveLength(before)
  })

  it('organizatörün üst üste işaretlenen mesajı reddedilince pano açık kalır ve uyarı gösterilir', async () => {
    const reason = 'Your message was rejected after repeated flagged messages.'
    board.add('earlier')
    await openBoard()
    board.intercept = (method, path) =>
      method === 'POST' && path.endsWith('/messages')
        ? problem(403, 'MESSAGE_REJECTED', reason)
        : undefined

    await write('spam again')
    await send()

    expect(await screen.findByRole('alert')).toHaveTextContent(reason)
    expect(screen.getByText('earlier')).toBeInTheDocument()
    expect(screen.getByLabelText('Write a message')).toHaveValue('spam again')
  })

  it('olmayan ilanda sunucunun mesajını gösterir', async () => {
    board.intercept = (_method, path) =>
      path.startsWith('/listings') ? problem(404, 'NOT_FOUND', 'This listing does not exist.') : undefined
    renderApp(BOARD)

    expect(await screen.findByRole('alert')).toHaveTextContent('This listing does not exist.')
    expect(screen.queryByRole('button', { name: 'Try again' })).not.toBeInTheDocument()
  })

  it('100 mesajdan fazlasını sayfa sayfa yükler', async () => {
    for (let i = 1; i <= 205; i++) board.add(`message ${i}`)
    await openBoard()

    expect(rows()).toHaveLength(205)
    expect(board.messageGets().map((call) => call.query.get('after'))).toEqual([null, 'm100', 'm200'])
  })
})

describe('US-37: mesaj silme', () => {
  it('US-37-S1: kendi mesajımı silerim ve mesaj kaybolur', async () => {
    board.add('typo', ME)
    await openBoard()

    await user.click(deleteIn('typo')!)

    await waitFor(() => expect(screen.queryByText('typo')).not.toBeInTheDocument())
    expect(board.stored[0]!.deleted).toBe(true)
    await poll()
    expect(screen.queryByText('typo')).not.toBeInTheDocument()
  })

  it('US-37-S2: organizatör katılımcının mesajını siler', async () => {
    board.role = 'organizer'
    board.add('spam', MERT)
    await openBoard()

    await user.click(deleteIn('spam')!)

    await waitFor(() => expect(screen.queryByText('spam')).not.toBeInTheDocument())
    expect(board.stored[0]!.deleted).toBe(true)
  })

  it('US-37-S3: katılımcı başkasının mesajında silme düğmesi görmez', async () => {
    board.add('hers', ECE)
    board.add('his', MERT)
    board.add('mine', ME)
    await openBoard()

    expect(deleteIn('hers')).toBeNull()
    expect(deleteIn('his')).toBeNull()
    expect(deleteIn('mine')).not.toBeNull()
  })

  it('US-37-S3: sunucu silmeyi reddederse hata görünür, mesaj kalır', async () => {
    board.add('mine', ME)
    await openBoard()
    board.intercept = (method) =>
      method === 'DELETE' ? problem(403, 'FORBIDDEN', 'You can only delete your own messages.') : undefined

    await user.click(deleteIn('mine')!)

    expect(await screen.findByRole('alert')).toHaveTextContent('You can only delete your own messages.')
    expect(screen.getByText('mine')).toBeInTheDocument()
    expect(deleteIn('mine')).toBeEnabled()
  })

  it('zaten silinmiş mesajı (404) hata göstermeden listeden kaldırır', async () => {
    board.role = 'organizer'
    const message = board.add('gone', MERT)
    await openBoard()
    board.remove(message)

    await user.click(deleteIn('gone')!)

    await waitFor(() => expect(screen.queryByText('gone')).not.toBeInTheDocument())
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})

describe('#164: silme süresi', () => {
  it('süre içindeki kendi mesajımda silme düğmesi var ve silebilirim', async () => {
    board.add('recent', ME, {}, WINDOW_MS - 60_000)
    await openBoard()

    await user.click(deleteIn('recent')!)

    await waitFor(() => expect(screen.queryByText('recent')).not.toBeInTheDocument())
    expect(board.stored[0]!.deleted).toBe(true)
  })

  it('süresi dolmuş kendi mesajımda silme düğmesi yok', async () => {
    board.add('old', ME, {}, WINDOW_MS + 60_000)
    await openBoard()

    expect(screen.getByText('old')).toBeInTheDocument()
    expect(deleteIn('old')).toBeNull()
  })

  it('süre sayfa açıkken dolarsa düğme tam sınırda kendiliğinden kalkar', async () => {
    board.add('ticking', ME)
    await openBoard()
    const until = board.sentAt.get('m1')! + WINDOW_MS

    // Sahte saat gerçek zamanla da ilerlediği için sınırdan 1 sn önce bakılır; tam sınır
    // (deletableUntil hariç) board-api.test.ts'te birim testiyle denetlenir.
    await act(() => vi.advanceTimersByTimeAsync(until - Date.now() - 1000))
    expect(deleteIn('ticking')).not.toBeNull()

    await act(() => vi.advanceTimersByTimeAsync(until - Date.now()))
    expect(deleteIn('ticking')).toBeNull()
    expect(screen.getByText('ticking')).toBeInTheDocument()
  })

  it('organizatör süreden bağımsız her mesajı silebilir (deletableUntil null)', async () => {
    board.role = 'organizer'
    board.add('ancient', MERT, {}, 10 * WINDOW_MS)
    board.add('own old', ME, {}, 10 * WINDOW_MS)
    await openBoard()

    expect(deleteIn('ancient')).not.toBeNull()
    expect(deleteIn('own old')).not.toBeNull()
    await act(() => vi.advanceTimersByTimeAsync(WINDOW_MS))
    expect(deleteIn('ancient')).not.toBeNull()

    await user.click(deleteIn('ancient')!)
    await waitFor(() => expect(screen.queryByText('ancient')).not.toBeInTheDocument())
  })

  it('sunucu 403 DELETE_WINDOW_PASSED dönerse mesajını gösterir ve düğmeyi kaldırır', async () => {
    board.add('late', ME, {}, WINDOW_MS - 60_000)
    await openBoard()
    // İstemci saati geride kalmış gibi: düğme görünürken sunucu süreyi dolmuş sayar.
    board.intercept = (method) =>
      method === 'DELETE' ? problem(403, 'DELETE_WINDOW_PASSED', WINDOW_PASSED) : undefined

    await user.click(deleteIn('late')!)

    expect(await screen.findByRole('alert')).toHaveTextContent(WINDOW_PASSED)
    expect(deleteIn('late')).toBeNull()
    expect(screen.getByText('late')).toBeInTheDocument()
    // Pano kapanmaz, yazmaya devam edilir.
    expect(screen.getByLabelText('Write a message')).toBeInTheDocument()
  })
})

describe('yoklama', () => {
  it('başkasının sildiği mesajı kaldırır, yenisini ekler', async () => {
    const old = board.add('will be deleted')
    board.add('stays')
    await openBoard()
    board.remove(old)
    board.add('new one')

    await poll()

    expect(screen.queryByText('will be deleted')).not.toBeInTheDocument()
    expect(rows()).toHaveLength(2)
    expect(screen.getByText('new one')).toBeInTheDocument()
  })

  it('changedSince, önceki syncedAt değerinin 5 saniye gerisidir', async () => {
    board.add('first')
    await openBoard()
    // serverTime: mesaj 1. sn, ilk listenin syncedAt'i 2. sn.
    await poll()

    const changes = board.messageGets().find((call) => call.query.has('changedSince'))!
    expect(Date.parse(changes.query.get('changedSince')!)).toBe(
      Date.parse('2026-11-28T09:00:02.000+03:00') - 5_000,
    )
  })

  it('bir turda 100 değişiklikten fazlası gelirse hiçbirini kaçırmaz', async () => {
    const messages = Array.from({ length: 150 }, (_, i) => board.add(`message ${i}`))
    await openBoard()
    for (const message of messages.slice(0, 140)) board.remove(message)

    await poll()

    expect(rows()).toHaveLength(10)
  })

  it('silinen mesajı, silmeden önce başlamış bir yoklamanın yanıtı geri getirmez', async () => {
    board.add('first')
    await openBoard()
    await write('oops')
    await send()
    await screen.findByText('oops')
    const stale = { ...board.stored[1]! }
    let release!: () => void
    const gate = new Promise<void>((resolve) => (release = resolve))
    board.intercept = (method, _path, query) =>
      method === 'GET' && query.has('after')
        ? gate.then(() => jsonResponse({ items: [stale], nextCursor: null, syncedAt: serverTime() }))
        : undefined
    await poll() // yoklama başladı, yanıtı bekliyor
    await user.click(deleteIn('oops')!)
    await waitFor(() => expect(screen.queryByText('oops')).not.toBeInTheDocument())

    await act(async () => {
      release()
      await vi.advanceTimersByTimeAsync(10)
    })

    expect(screen.queryByText('oops')).not.toBeInTheDocument()
  })

  it('önceki tur bitmeden yenisi başlamaz', async () => {
    await openBoard()
    board.intercept = (method, path) =>
      method === 'GET' && path.endsWith('/messages') ? new Promise<Response>(() => {}) : undefined
    await poll()
    const before = board.calls.length
    await poll()
    await poll()

    expect(board.calls).toHaveLength(before)
  })

  it('sekme gizliyken durur, görünür olunca hemen yoklar', async () => {
    board.add('first')
    await openBoard()
    act(() => setHidden(true))
    const before = board.calls.length
    await poll()
    await poll()
    expect(board.calls).toHaveLength(before)

    board.add('while away')
    act(() => setHidden(false))

    expect(await screen.findByText('while away')).toBeInTheDocument()
  })

  it('yoklama sürerken gizlenip görünen sekme ikinci bir tur başlatmaz', async () => {
    await openBoard()
    board.intercept = (method, path) =>
      method === 'GET' && path.endsWith('/messages') ? new Promise<Response>(() => {}) : undefined
    await poll()
    const before = board.calls.length

    act(() => setHidden(true))
    act(() => setHidden(false))
    await act(() => vi.advanceTimersByTimeAsync(10))

    expect(board.calls).toHaveLength(before)
  })

  it('yoklama sürerken gizlenen sekmede sonraki tur kurulmaz', async () => {
    await openBoard()
    let release!: () => void
    const gate = new Promise<void>((resolve) => (release = resolve))
    board.intercept = (method, _path, query) =>
      method === 'GET' && !query.has('changedSince')
        ? gate.then(() => jsonResponse({ items: [], nextCursor: null, syncedAt: serverTime() }))
        : undefined
    await poll()
    act(() => setHidden(true))
    await act(async () => {
      release()
      await vi.advanceTimersByTimeAsync(10)
    })
    const before = board.calls.length

    await poll()
    await poll()

    expect(board.calls).toHaveLength(before)
  })

  it('geç gelen eski bir yanıt, daha yeni moderasyon durumunu ezmez', async () => {
    const message = board.add('bad', MERT)
    await openBoard()
    const stale = { ...message }
    board.change(message, { moderationStatus: 'removed' })
    await poll()
    expect(screen.queryByText('bad')).not.toBeInTheDocument()
    board.intercept = (method, _path, query) =>
      method === 'GET' && query.has('changedSince')
        ? jsonResponse({ items: [stale], nextCursor: null, syncedAt: serverTime() })
        : undefined

    await poll()

    expect(screen.queryByText('bad')).not.toBeInTheDocument()
  })

  it('sayfadan çıkınca yoklama durur', async () => {
    const router = await openBoard()
    await act(() => router.navigate('/'))
    const before = board.messageGets().length
    await poll()

    expect(board.messageGets()).toHaveLength(before)
  })
})

describe('moderasyon', () => {
  it('incelemedeki mesajı yalnızca yazarı, etiketle görür', async () => {
    board.add('my flagged text', ME, { moderationStatus: 'under_review' })
    board.add('his flagged text', MERT, { moderationStatus: 'under_review' })
    await openBoard()

    expect(rows()).toHaveLength(1)
    expect(row('my flagged text')).toHaveTextContent('Under review')
    expect(screen.queryByText('his flagged text')).not.toBeInTheDocument()
    expect(screen.queryByText('Mert Participant')).not.toBeInTheDocument()
  })

  it('gönderilen mesaj incelemeye alınırsa etiketle görünür', async () => {
    await openBoard()
    board.intercept = (method) =>
      method === 'POST'
        ? jsonResponse(board.add('flagged', ME, { moderationStatus: 'under_review' }), 201)
        : undefined
    await write('flagged')
    await send()

    expect(await screen.findByText('Under review')).toBeInTheDocument()
  })

  it('geri getirilen mesaj yerinde görünür; kaldırılan diğerlerinden gizlenir', async () => {
    const held = board.add('restored', MERT, { moderationStatus: 'under_review' })
    const bad = board.add('bad', MERT)
    const mine = board.add('mine', ME)
    await openBoard()
    board.change(held, { moderationStatus: 'visible' })
    board.change(bad, { moderationStatus: 'removed' })
    board.change(mine, { moderationStatus: 'removed' })

    await poll()

    expect(screen.queryByText('bad')).not.toBeInTheDocument()
    expect(rows()).toHaveLength(2)
    expect(rows()[0]).toHaveTextContent('restored')
    expect(rows()[1]).toHaveTextContent('Removed by a moderator')
  })
})

describe('ilan detayına gömülü pano', () => {
  function renderEmbedded() {
    render(
      <MemoryRouter>
        <AuthProvider>
          <MessageBoard
            listingId={LISTING_ID}
            listing={{
              id: LISTING_ID,
              title: 'Forest hike',
              organizer: ECE,
              viewer: { role: 'participant' },
            }}
          />
        </AuthProvider>
      </MemoryRouter>,
    )
  }

  it('ilan başlığını h1 olarak çizmez, "Message board" başlığını gösterir', async () => {
    board.add('Please bring water.', ECE)
    renderEmbedded()

    expect(await screen.findByText('Please bring water.')).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Message board' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { level: 1 })).not.toBeInTheDocument()
    expect(screen.queryByText('Forest hike')).not.toBeInTheDocument()
    expect(row('Please bring water.')).toHaveTextContent('Ece Organizer · Organizer')
  })

  it('yüklenirken bölüm içinde gösterge çizer ve ilanı yeniden istemez', async () => {
    renderEmbedded()

    const section = screen.getByRole('region', { name: 'Message board' })
    expect(within(section).getByRole('status')).toHaveTextContent('Loading messages…')
    expect(await screen.findByText('No messages yet.')).toBeInTheDocument()
    expect(board.calls.some((call) => call.path === `/listings/${LISTING_ID}`)).toBe(false)
  })

  it('erişim yoksa açıklamayı bölüm içinde gösterir', async () => {
    board.intercept = (_method, path) =>
      path.endsWith('/messages') ? problem(403, 'BOARD_ACCESS_DENIED', 'x') : undefined
    renderEmbedded()

    expect(await screen.findByText(DENIED)).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Message board' })).toBeInTheDocument()
    expect(screen.queryByLabelText('Write a message')).not.toBeInTheDocument()
  })

  it('yükleme hatasında "Try again" panoyu yeniden yükler', async () => {
    board.add('first')
    board.intercept = (_method, path) =>
      path.endsWith('/messages') ? problem(500, 'INTERNAL_ERROR', 'x') : undefined
    renderEmbedded()
    const retry = await screen.findByRole('button', { name: 'Try again' })
    board.intercept = () => undefined

    await user.click(retry)

    expect(await screen.findByText('first')).toBeInTheDocument()
  })
})

describe('doğrulama', () => {
  it('boş mesaj gönderilmez', async () => {
    await openBoard()
    await write('   ')
    await send()

    expect(screen.getByText('Write a message first.')).toBeInTheDocument()
    expect(board.calls.some((call) => call.method === 'POST')).toBe(false)
  })

  it('1000 karakterden uzun mesaj gönderilmez; emoji bir karakter sayılır', async () => {
    await openBoard()
    const field = screen.getByLabelText('Write a message')
    await user.click(field)
    await user.paste('a'.repeat(1001))
    await send()
    expect(screen.getByText('Message must be at most 1000 characters.')).toBeInTheDocument()
    expect(board.calls.some((call) => call.method === 'POST')).toBe(false)

    await user.clear(field)
    await user.paste('🥾'.repeat(1000))
    await send()
    await waitFor(() => expect(board.stored).toHaveLength(1))
  })

  it('sunucunun alan hatasını (422) gösterir ve metni korur', async () => {
    await openBoard()
    board.intercept = (method) =>
      method === 'POST'
        ? problem(422, 'VALIDATION_FAILED', 'x', [{ field: 'body', code: 'x', message: 'Not allowed here.' }])
        : undefined
    await write('hello')
    await send()

    expect(await screen.findByText('Not allowed here.')).toBeInTheDocument()
    expect(screen.getByLabelText('Write a message')).toHaveValue('hello')
  })
})

describe('hatalar', () => {
  it('oturum yoksa girişe yönlendirir', async () => {
    localStorage.clear()
    const { clearSession } = await import('@/lib/auth-storage')
    clearSession()
    renderApp(BOARD)

    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
  })

  it('yoklamada 401 gelirse girişe gider ve dönüş adresini saklar', async () => {
    const router = await openBoard()
    board.intercept = () => problem(401, 'UNAUTHENTICATED', 'Sign in to continue.')

    await poll()

    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
    expect(router.state.location.state).toEqual({ from: BOARD })
  })

  it('ilk yüklemede ağ hatası: tekrar dene ile yüklenir', async () => {
    board.add('hello')
    board.intercept = (_method, path) => {
      if (path.endsWith('/messages')) throw new TypeError('Failed to fetch')
      return undefined
    }
    renderApp(BOARD)
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not reach the server.')

    board.intercept = () => undefined
    await user.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await screen.findByText('hello')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('yoklamada ağ hatası: mesajlar kalır, sonraki tur kendiliğinden düzelir', async () => {
    board.add('hello')
    await openBoard()
    board.intercept = () => {
      throw new TypeError('Failed to fetch')
    }
    await poll()
    expect(screen.getByRole('alert')).toHaveTextContent('Could not reach the server.')
    expect(screen.getByText('hello')).toBeInTheDocument()

    board.intercept = () => undefined
    board.add('back online')
    await poll()

    expect(screen.getByText('back online')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('yoklamada ağ hatası: tekrar dene hemen yoklar', async () => {
    await openBoard()
    board.intercept = () => {
      throw new TypeError('Failed to fetch')
    }
    await poll()
    board.intercept = () => undefined
    board.add('back online')

    await user.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await screen.findByText('back online')).toBeInTheDocument()
  })

  it('gönderirken ağ hatası: metin kaybolmaz', async () => {
    await openBoard()
    board.intercept = (method) => {
      if (method === 'POST') throw new TypeError('Failed to fetch')
      return undefined
    }
    await write('keep me')
    await send()

    expect(await screen.findByRole('alert')).toHaveTextContent('Could not reach the server.')
    expect(screen.getByLabelText('Write a message')).toHaveValue('keep me')
    expect(screen.getByRole('button', { name: 'Send' })).toBeEnabled()
  })
})

describe('US-29: mesaj şikayeti ve ilana dönüş', () => {
  it('ilana dönüş bağlantısı vardır; başkasının görünür mesajında şikayet düğmesi görünür, kendi mesajında görünmez', async () => {
    board.add('others visible', MERT)
    board.add('my message', ME)
    board.add('my flagged', ME, { moderationStatus: 'under_review' })
    await openBoard()

    expect(screen.getByRole('link', { name: 'Back to listing' })).toHaveAttribute(
      'href',
      `/listings/${LISTING_ID}`,
    )
    expect(within(row('others visible')).getByRole('button', { name: 'Report' })).toBeInTheDocument()
    expect(within(row('my message')).queryByRole('button', { name: 'Report' })).not.toBeInTheDocument()
    expect(within(row('my flagged')).queryByRole('button', { name: 'Report' })).not.toBeInTheDocument()
  })

  it('başkasının mesajını şikayet edince POST /reports gider', async () => {
    const sent: unknown[] = []
    board.add('rude text', MERT)
    await openBoard()
    board.intercept = (method, path) => {
      if (method === 'POST' && path === '/reports') {
        sent.push(path)
        return jsonResponse({ id: 'r1', status: 'open', createdAt: '2026-12-12T10:00:00+03:00' }, 201)
      }
      return undefined
    }

    await user.click(within(row('rude text')).getByRole('button', { name: 'Report' }))
    await user.click(screen.getByLabelText('Harassment'))
    await user.click(screen.getByRole('button', { name: 'Send report' }))

    expect(await screen.findByRole('status')).toHaveTextContent(
      'Thank you. Moderators will review your report.',
    )
    expect(sent).toEqual(['/reports'])
  })
})
