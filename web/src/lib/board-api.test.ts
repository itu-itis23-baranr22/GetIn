import { describe, expect, it } from 'vitest'
import { isDeletable, nextDeleteDeadline, type BoardMessage } from '@/lib/board-api'

const UNTIL = '2026-12-23T18:00:00+03:00'
const until = Date.parse(UNTIL)

function message(overrides: Partial<BoardMessage> = {}): BoardMessage {
  return {
    id: 'm1',
    author: { id: 'u', displayName: 'Ada' },
    body: 'hi',
    moderationStatus: 'visible',
    deleted: false,
    createdAt: '2026-12-23T15:00:00+03:00',
    updatedAt: '2026-12-23T15:00:00+03:00',
    canDelete: true,
    deletableUntil: UNTIL,
    ...overrides,
  }
}

describe('isDeletable (#164)', () => {
  it('süre içinde silinebilir', () => {
    expect(isDeletable(message(), until - 60_000)).toBe(true)
    expect(isDeletable(message(), until - 1)).toBe(true)
  })

  it('deletableUntil anı dahil değildir: tam sınırda ve sonrasında silinemez', () => {
    expect(isDeletable(message(), until)).toBe(false)
    expect(isDeletable(message(), until + 1)).toBe(false)
  })

  it('canDelete true ve deletableUntil null ise süresiz silinebilir (organizatör)', () => {
    expect(isDeletable(message({ deletableUntil: null }), until + 365 * 24 * 3_600_000)).toBe(true)
  })

  it('canDelete false ise hiç silinemez', () => {
    expect(isDeletable(message({ canDelete: false, deletableUntil: null }), 0)).toBe(false)
  })
})

describe('nextDeleteDeadline (#164)', () => {
  it('henüz dolmamış en yakın süreyi döner; süresizleri ve silinemezleri atlar', () => {
    const messages = [
      message({ id: 'a', deletableUntil: '2026-12-23T19:00:00+03:00' }),
      message({ id: 'b' }),
      message({ id: 'c', deletableUntil: null }),
      message({ id: 'd', canDelete: false, deletableUntil: null }),
      message({ id: 'e', deletableUntil: '2026-12-23T17:00:00+03:00' }),
    ]
    expect(nextDeleteDeadline(messages, Date.parse('2026-12-23T17:30:00+03:00'))).toBe(until)
    // Tam sınırdaki süre dolmuş sayılır; sıradaki döner.
    expect(nextDeleteDeadline(messages, until)).toBe(Date.parse('2026-12-23T19:00:00+03:00'))
    expect(nextDeleteDeadline(messages, Date.parse('2026-12-23T20:00:00+03:00'))).toBeNull()
  })
})
