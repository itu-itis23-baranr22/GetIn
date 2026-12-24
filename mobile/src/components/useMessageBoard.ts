import { useCallback, useEffect, useRef, useState } from 'react';
import { AppState } from 'react-native';
import { ApiResponseError } from '../api/response';
import { errorMessage, problemCode } from '../api/client';
import { deleteMessage, listMessages, MESSAGE_PAGE_SIZE, postMessage } from '../api/endpoints';
import type { BoardMessage } from '../api/types';

/** FR-31, US-23-S1: mesaj 10 sn içinde görünmeli; ağ gecikmesine pay bırakmak için 8 sn. */
export const POLL_INTERVAL_MS = 8_000;

/**
 * Backend `updatedAt`'i commit'ten önce yazar; o arada gelen yoklama değişikliği göremez. Bu yüzden
 * her `changedSince` biraz geriden istenir; aynı değişikliğin yeniden uygulanması zararsızdır.
 */
const CHANGE_OVERLAP_MS = 5_000;

export type BoardState =
  | { phase: 'loading' }
  | { phase: 'failed'; error: string }
  | { phase: 'denied'; reason?: string }
  | { phase: 'ready'; messages: BoardMessage[]; pollError: string | null };

function overlap(syncedAt: string): string {
  return new Date(Date.parse(syncedAt) - CHANGE_OVERLAP_MS).toISOString();
}

/**
 * Silmeden hemen sonra, sunucudaki değer yoklamayla gelene kadar gösterilen iz
 * (backend: board_service.deletion_trace).
 */
function traceOf(message: BoardMessage, viewerId: string): BoardMessage['deletedBy'] {
  if (message.moderationStatus !== 'visible') return null;
  return message.author?.id === viewerId ? 'author' : 'organizer';
}

/** Aynı offset'li ISO metinleri (mikrosaniyeli) metin olarak doğru sıralanır; Date yalnızca ms tutar. */
function byCreation(a: BoardMessage, b: BoardMessage): number {
  return a.createdAt < b.createdAt ? -1 : a.createdAt > b.createdAt ? 1 : 0;
}

/**
 * Gelenleri ekler ya da günceller, izi gösterilmeyen silinmişleri çıkarır. Eski bir yanıt yeni
 * bilgiyi ezmez; silme geri alınamadığı için silinmiş bir mesaj da geri gelmez.
 */
function merge(current: BoardMessage[], incoming: BoardMessage[], removedIds: ReadonlySet<string>): BoardMessage[] {
  const byId = new Map(current.map((message) => [message.id, message]));
  for (const message of incoming) {
    const known = byId.get(message.id);
    if (known?.deleted && !message.deleted) continue;
    if (!known || known.updatedAt <= message.updatedAt) byId.set(message.id, message);
  }
  return [...byId.values()].filter((message) => !removedIds.has(message.id)).sort(byCreation);
}

/**
 * Bir ilanın mesaj panosu (FR-30 – FR-32): ilk yükleme, yoklama, gönderme ve silme. Uygulama arka
 * plandayken yoklama durur, öne gelince hemen yenilenir. Web karşılığı: web/src/hooks/useMessageBoard.ts.
 */
export function useMessageBoard(listingId: string, viewerId: string) {
  const [state, setState] = useState<BoardState>({ phase: 'loading' });
  const pollerRef = useRef<{ refresh: () => void; stop: () => void } | null>(null);
  // İzi gösterilmeyen silinmiş mesajlar: silmeden önce başlamış bir yoklamanın yanıtı onları geri getirmesin.
  const removedIdsRef = useRef(new Set<string>());

  const apply = useCallback((incoming: BoardMessage[], options: { onlyKnown?: boolean } = {}) => {
    for (const message of incoming) {
      if (message.deleted && !message.deletedBy) removedIdsRef.current.add(message.id);
    }
    setState((previous) => {
      if (previous.phase !== 'ready') return previous;
      const known = new Set(previous.messages.map((message) => message.id));
      const accepted = options.onlyKnown ? incoming.filter((message) => known.has(message.id)) : incoming;
      return { ...previous, messages: merge(previous.messages, accepted, removedIdsRef.current) };
    });
  }, []);

  /** Panoyu kapatan hata (erişim kalktı); kapattıysa true. 401 ve askı AuthProvider'da işlenir. */
  const closeOn = useCallback((error: unknown): boolean => {
    const code = problemCode(error);
    if (code === 'BOARD_ACCESS_DENIED') {
      pollerRef.current?.stop();
      setState({ phase: 'denied' });
      return true;
    }
    if (code === 'REMOVED_FOR_FLAGGED_MESSAGES') {
      pollerRef.current?.stop();
      setState({ phase: 'denied', reason: errorMessage(error) });
      return true;
    }
    return false;
  }, []);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    let running = false;
    let loaded = false;
    let stopped = false;
    let disposed = false;
    let active = AppState.currentState !== 'background';
    /** Sunucudan alınan son mesaj; kendi gönderdiğim mesaj bunu ilerletmez. */
    let cursor: string | undefined;
    let changedSince = '';

    async function fetchNew() {
      const items: BoardMessage[] = [];
      let firstSyncedAt: string | undefined;
      for (;;) {
        const page = await listMessages(listingId, cursor ? { after: cursor } : {});
        firstSyncedAt ??= page.syncedAt;
        items.push(...page.items);
        cursor = page.items.at(-1)?.id ?? cursor;
        if (page.nextCursor === null) return { items, syncedAt: firstSyncedAt };
      }
    }

    async function load() {
      cursor = undefined;
      const { items, syncedAt } = await fetchNew();
      changedSince = overlap(syncedAt);
      loaded = true;
      if (!disposed) setState({ phase: 'ready', messages: merge([], items, removedIdsRef.current), pollError: null });
    }

    async function poll() {
      apply((await fetchNew()).items);
      for (;;) {
        const { items, syncedAt } = await listMessages(listingId, { changedSince });
        apply(items, { onlyKnown: true });
        const last = items.at(-1)?.updatedAt;
        // Sayfa doluysa kalanlar son değişiklikten itibaren istenir; syncedAt'e geçilseydi kaçarlardı.
        const more = items.length >= MESSAGE_PAGE_SIZE && last !== undefined && last !== changedSince;
        changedSince = more ? last : overlap(syncedAt);
        if (!more) break;
      }
      setState((previous) => (previous.phase === 'ready' && previous.pollError !== null ? { ...previous, pollError: null } : previous));
    }

    function handle(error: unknown) {
      if (disposed || closeOn(error)) return;
      const message = errorMessage(error);
      const gone = error instanceof ApiResponseError && error.status === 404;
      if (!loaded || gone) {
        stopped = true;
        setState({ phase: 'failed', error: message });
        return;
      }
      setState((previous) => (previous.phase === 'ready' ? { ...previous, pollError: message } : previous));
    }

    async function run() {
      clearTimeout(timer);
      if (running || stopped || disposed) return;
      running = true;
      try {
        await (loaded ? poll() : load());
      } catch (error) {
        handle(error);
      } finally {
        running = false;
        if (!stopped && !disposed && active) timer = setTimeout(run, POLL_INTERVAL_MS);
      }
    }

    const subscription = AppState.addEventListener('change', (next) => {
      active = next === 'active';
      if (active) void run();
      else clearTimeout(timer);
    });
    pollerRef.current = {
      refresh: () => {
        stopped = false;
        void run();
      },
      stop: () => {
        stopped = true;
        clearTimeout(timer);
      },
    };
    void run();
    return () => {
      disposed = true;
      clearTimeout(timer);
      subscription.remove();
      pollerRef.current = null;
    };
  }, [listingId, apply, closeOn]);

  const retry = useCallback(() => {
    setState((previous) => (previous.phase === 'failed' ? { phase: 'loading' } : previous));
    pollerRef.current?.refresh();
  }, []);

  /** Gönderilen mesajı yoklamayı beklemeden ekler; hata olursa fırlatır. */
  const send = useCallback(async (text: string) => {
    try {
      apply([await postMessage(listingId, text)]);
    } catch (error) {
      if (!closeOn(error)) throw error;
    }
  }, [listingId, apply, closeOn]);

  /** Mesajı siler; zaten silinmişse (404) yalnızca listeyi günceller. */
  const remove = useCallback(async (message: BoardMessage) => {
    try {
      await deleteMessage(listingId, message.id);
    } catch (error) {
      if (closeOn(error)) return;
      // Süre bu arada dolmuş: sunucunun açıklaması gösterilir, silme düğmesi kalkar (#164).
      if (problemCode(error) === 'DELETE_WINDOW_PASSED') apply([{ ...message, canDelete: false }]);
      if (!(error instanceof ApiResponseError && error.status === 404)) throw error;
    }
    apply([{ ...message, body: null, deleted: true, deletedBy: traceOf(message, viewerId) }]);
  }, [listingId, viewerId, apply, closeOn]);

  return { state, retry, send, remove };
}
