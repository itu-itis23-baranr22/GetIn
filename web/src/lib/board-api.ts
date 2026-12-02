import { apiFetch } from '@/lib/api'
import { API_PREFIX } from '@/lib/env'

export const MAX_MESSAGE_LENGTH = 1000
/** Backend'in bir istekte döndürdüğü en fazla mesaj (board_service.MAX_PAGE). */
export const MESSAGE_PAGE_SIZE = 100

/** Pano mesajı (backend: app/schemas/message.py, MessageOut). */
export interface BoardMessage {
  id: string
  /** Hesabını silmiş yazarda null. */
  author: { id: string; displayName: string } | null
  /** Silinmişse ya da bakan kullanıcıdan gizliyse (incelemede, kaldırılmış) null. */
  body: string | null
  moderationStatus: 'visible' | 'under_review' | 'removed'
  deleted: boolean
  createdAt: string
  updatedAt: string
}

export interface MessageList {
  items: BoardMessage[]
  /** Daha fazla mesaj varsa sonraki `after`. `changedSince` yanıtında her zaman null. */
  nextCursor: string | null
  /** Sunucu saati; sonraki `changedSince`. */
  syncedAt: string
}

/** Panonun ilan detayından kullandığı alanlar (backend: app/schemas/listing.py, ListingDetail). */
export interface BoardListing {
  id: string
  title: string
  organizer: { id: string; displayName: string }
  viewer: { role: 'organizer' | 'participant' | 'applicant' | 'none' }
}

const listingPath = (listingId: string) => `${API_PREFIX}/listings/${encodeURIComponent(listingId)}`

export function getBoardListing(listingId: string, signal?: AbortSignal): Promise<BoardListing> {
  return apiFetch<BoardListing>(listingPath(listingId), { signal })
}

export function listMessages(
  listingId: string,
  params: { after?: string; changedSince?: string },
  signal?: AbortSignal,
): Promise<MessageList> {
  const query = new URLSearchParams({ ...params, limit: String(MESSAGE_PAGE_SIZE) })
  return apiFetch<MessageList>(`${listingPath(listingId)}/messages?${query}`, { signal })
}

export function postMessage(listingId: string, body: string): Promise<BoardMessage> {
  return apiFetch<BoardMessage>(`${listingPath(listingId)}/messages`, {
    method: 'POST',
    body: JSON.stringify({ body }),
  })
}

export function deleteMessage(listingId: string, messageId: string): Promise<void> {
  return apiFetch<void>(`${listingPath(listingId)}/messages/${encodeURIComponent(messageId)}`, {
    method: 'DELETE',
  })
}

/** Backend'in mesaj kuralları (MessageCreate): kırpıldıktan sonra 1–1000 karakter (kod noktası). */
export function validateMessage(text: string): string | undefined {
  const length = [...text.trim()].length
  if (length === 0) return 'Write a message first.'
  if (length > MAX_MESSAGE_LENGTH) return `Message must be at most ${MAX_MESSAGE_LENGTH} characters.`
  return undefined
}
