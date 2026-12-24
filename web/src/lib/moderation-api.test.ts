import { describe, expect, it } from 'vitest'
import { canViewBoard, type QueueItem, type QueueKind, type QueueStatus, type SubjectType } from '@/lib/moderation-api'

const item = (kind: QueueKind, type: SubjectType, status: QueueStatus = 'open'): QueueItem => ({
  id: 'case-1',
  kind,
  status,
  subject: { type, id: 'x', preview: '' },
  concernedUser: null,
  reason: 'spam',
  source: null,
  reportCount: 0,
  reports: [],
  availableActions: [],
  decision: null,
  decisionReason: null,
  createdAt: '2026-12-01T09:00:00+03:00',
})

describe('#170: canViewBoard', () => {
  it('açık şikayet ve AI işareti vakalarında, yalnızca mesaj ve ilan konularında doğru', () => {
    for (const kind of ['report', 'flagged_content'] as const) {
      expect(canViewBoard(item(kind, 'message'))).toBe(true)
      expect(canViewBoard(item(kind, 'listing'))).toBe(true)
      for (const type of ['user', 'club', 'bio', 'no_show'] as const) {
        expect(canViewBoard(item(kind, type))).toBe(false)
      }
    }
  })

  it('karara bağlanmış vakada ve kulüp isteği ya da itirazda yanlış', () => {
    expect(canViewBoard(item('report', 'message', 'resolved'))).toBe(false)
    expect(canViewBoard(item('flagged_content', 'listing', 'resolved'))).toBe(false)
    expect(canViewBoard(item('club_request', 'club'))).toBe(false)
    expect(canViewBoard(item('no_show_dispute', 'no_show'))).toBe(false)
  })
})
