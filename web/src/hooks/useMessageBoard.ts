import { useCallback, useEffect, useRef, useState } from 'react'
import {
  deleteMessage,
  getBoardListing,
  listMessages,
  MESSAGE_PAGE_SIZE,
  postMessage,
  type BoardListing,
  type BoardMessage,
} from '@/lib/board-api'
import { errorMessage, toProblem } from '@/lib/problem'

/** FR-31, US-23-S1: mesaj 10 sn içinde görünmeli; ağ gecikmesine pay bırakmak için 8 sn. */
export const POLL_INTERVAL_MS = 8_000
/**
 * Backend `updatedAt`'i commit'ten önce yazar; o arada gelen yoklama değişikliği göremez. Bu yüzden
 * her `changedSince` biraz geriden istenir; aynı değişikliğin yeniden uygulanması zararsızdır.
 */
const CHANGE_OVERLAP_MS = 5_000

export type BoardState =
  | { phase: 'loading' }
  /** `retryable` değilse (ilan yok) yeniden denemenin anlamı yoktur. */
  | { phase: 'failed'; error: string; retryable: boolean }
  | { phase: 'denied'; reason?: string }
  /** `listing`, `loadListing` kapalıysa null'dur. */
  | {
      phase: 'ready'
      listing: BoardListing | null
      messages: BoardMessage[]
      pollError: string | null
    }

function overlap(syncedAt: string): string {
  return new Date(Date.parse(syncedAt) - CHANGE_OVERLAP_MS).toISOString()
}

/** Aynı offset'li ISO metinleri (mikrosaniyeli) metin olarak doğru sıralanır; Date yalnızca ms tutar. */
function byCreation(a: BoardMessage, b: BoardMessage): number {
  return a.createdAt < b.createdAt ? -1 : a.createdAt > b.createdAt ? 1 : 0
}

/** Gelenleri ekler ya da günceller, silinenleri çıkarır. Eski bir yanıt yeni bilgiyi ezmez. */
function merge(
  current: BoardMessage[],
  incoming: BoardMessage[],
  removedIds: ReadonlySet<string>,
): BoardMessage[] {
  const byId = new Map(current.map((message) => [message.id, message]))
  for (const message of incoming) {
    const known = byId.get(message.id)
    if (!known || known.updatedAt <= message.updatedAt) byId.set(message.id, message)
  }
  return [...byId.values()].filter((message) => !removedIds.has(message.id)).sort(byCreation)
}

interface Poller {
  refresh: () => void
  stop: () => void
}

/**
 * Bir ilanın mesaj panosu: ilk yükleme, yoklama, gönderme ve silme (FR-30 – FR-32).
 * `listingId` değişince bileşen `key` ile yeniden kurulmalıdır (bkz. MessageBoard).
 * `loadListing`: ilan zaten eldeyse (detay sayfası) kapatılır, ilan ikinci kez istenmez.
 */
export function useMessageBoard(listingId: string, loadListing = true) {
  const [state, setState] = useState<BoardState>({ phase: 'loading' })
  const pollerRef = useRef<Poller | null>(null)
  // Silinen mesajlar: silmeden önce başlamış bir yoklamanın yanıtı onları geri getirmesin.
  const removedIdsRef = useRef(new Set<string>())

  const apply = useCallback((incoming: BoardMessage[], options: { onlyKnown?: boolean } = {}) => {
    for (const message of incoming) if (message.deleted) removedIdsRef.current.add(message.id)
    setState((previous) => {
      if (previous.phase !== 'ready') return previous
      const known = new Set(previous.messages.map((message) => message.id))
      const accepted = options.onlyKnown ? incoming.filter((m) => known.has(m.id)) : incoming
      return { ...previous, messages: merge(previous.messages, accepted, removedIdsRef.current) }
    })
  }, [])

  /** Panonun tamamını kapatan hatalar; kapattıysa true. 401 ve askı AuthProvider'da işlenir. */
  const closeOn = useCallback((error: unknown): boolean => {
    const problem = toProblem(error)
    if (problem?.code === 'BOARD_ACCESS_DENIED') {
      pollerRef.current?.stop()
      setState({ phase: 'denied' }) // mesajlar da ekrandan kalkar
      return true
    }
    if (problem?.code === 'REMOVED_FOR_FLAGGED_MESSAGES') {
      pollerRef.current?.stop()
      setState({ phase: 'denied', reason: errorMessage(error) })
      return true
    }
    return false
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    let timer: ReturnType<typeof setTimeout> | undefined
    let running = false
    let loaded = false
    let stopped = false
    /** Sunucudan alınan son mesaj. Kendi gönderdiğim mesaj bunu ilerletmez: ondan hemen önce
     * yazılmış ve henüz alınmamış bir mesaj atlanırdı. */
    let cursor: string | undefined
    let changedSince = ''

    /** İmleçten sonraki tüm mesajlar ve ilk sayfanın sunucu saati. */
    async function fetchNew() {
      const items: BoardMessage[] = []
      let firstSyncedAt: string | undefined
      for (;;) {
        const page = await listMessages(listingId, cursor ? { after: cursor } : {}, signal)
        firstSyncedAt ??= page.syncedAt
        items.push(...page.items)
        cursor = page.items.at(-1)?.id ?? cursor
        if (page.nextCursor === null) return { items, syncedAt: firstSyncedAt }
      }
    }

    async function load() {
      cursor = undefined
      const [listing, { items, syncedAt }] = await Promise.all([
        loadListing ? getBoardListing(listingId, signal) : null,
        fetchNew(),
      ])
      changedSince = overlap(syncedAt)
      loaded = true
      if (signal.aborted) return
      setState({
        phase: 'ready',
        listing,
        messages: merge([], items, removedIdsRef.current),
        pollError: null,
      })
    }

    async function poll() {
      apply((await fetchNew()).items)
      for (;;) {
        const { items, syncedAt } = await listMessages(listingId, { changedSince }, signal)
        // Listede olmayan mesajlar `after` ile gelir.
        apply(items, { onlyKnown: true })
        const last = items.at(-1)?.updatedAt
        // `changedSince` yanıtında nextCursor yoktur: sayfa doluysa kalanlar son değişiklikten
        // itibaren istenir; syncedAt'e geçilseydi kaçarlardı.
        const more = items.length >= MESSAGE_PAGE_SIZE && last !== undefined && last !== changedSince
        changedSince = more ? last : overlap(syncedAt)
        if (!more) break
      }
      setState((previous) =>
        previous.phase === 'ready' && previous.pollError !== null
          ? { ...previous, pollError: null }
          : previous,
      )
    }

    function handle(error: unknown) {
      if (signal.aborted || closeOn(error)) return
      const problem = toProblem(error)
      const message = errorMessage(error)
      const gone = problem?.status === 404
      if (!loaded || gone) {
        stopped = true
        setState({ phase: 'failed', error: message, retryable: !gone })
        return
      }
      setState((previous) =>
        previous.phase === 'ready' ? { ...previous, pollError: message } : previous,
      )
    }

    async function run() {
      clearTimeout(timer)
      if (running || stopped) return
      running = true
      try {
        await (loaded ? poll() : load())
      } catch (error) {
        handle(error)
      } finally {
        running = false
        if (!stopped && !signal.aborted && !document.hidden) timer = setTimeout(run, POLL_INTERVAL_MS)
      }
    }

    function onVisibilityChange() {
      if (document.hidden) clearTimeout(timer)
      else void run()
    }

    pollerRef.current = {
      refresh: () => {
        stopped = false
        void run()
      },
      stop: () => {
        stopped = true
        clearTimeout(timer)
      },
    }
    document.addEventListener('visibilitychange', onVisibilityChange)
    void run()
    return () => {
      controller.abort()
      clearTimeout(timer)
      document.removeEventListener('visibilitychange', onVisibilityChange)
      pollerRef.current = null
    }
  }, [listingId, loadListing, apply, closeOn])

  const retry = useCallback(() => {
    setState((previous) => (previous.phase === 'failed' ? { phase: 'loading' } : previous))
    pollerRef.current?.refresh()
  }, [])

  /** Gönderilen mesajı yoklamayı beklemeden ekler; hata olursa fırlatır. */
  const send = useCallback(
    async (text: string) => {
      try {
        apply([await postMessage(listingId, text)])
      } catch (error) {
        if (!closeOn(error)) throw error
      }
    },
    [listingId, apply, closeOn],
  )

  /** Mesajı siler; hata olursa fırlatır. Zaten silinmişse (404) yalnızca listeden kaldırır. */
  const remove = useCallback(
    async (message: BoardMessage) => {
      try {
        await deleteMessage(listingId, message.id)
      } catch (error) {
        if (closeOn(error)) return
        if (toProblem(error)?.status !== 404) throw error
      }
      apply([{ ...message, deleted: true }])
    },
    [listingId, apply, closeOn],
  )

  return { state, retry, send, remove }
}
