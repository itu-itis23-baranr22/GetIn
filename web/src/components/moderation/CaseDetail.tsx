import { useId, useState } from 'react'
import { Link } from 'react-router'
import CaseConversation from '@/components/moderation/CaseConversation'
import { Badge, Note, Select } from '@/components/moderation/parts'
import ReinstateButton from '@/components/moderation/ReinstateButton'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import {
  canViewBoard,
  caseTitle,
  decideCase,
  decideClubRequest,
  decideDispute,
  formatDateTime,
  reasonLabel,
  REASON_MAX,
  sourceLabel,
  suspendUser,
  validateReason,
  type ModerationAction,
  type QueueItem,
} from '@/lib/moderation-api'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'

const SUSPENSION_DAYS = [1, 3, 7, 30]
const DAY_MS = 24 * 60 * 60 * 1000

function actionLabel(action: ModerationAction, item: QueueItem): string {
  switch (action) {
    case 'restore':
      return item.subject.type === 'user' ? 'Dismiss report' : 'Restore'
    case 'remove':
      return 'Remove content'
    case 'suspend':
      return 'Suspend account'
    case 'ban':
      return 'Ban account'
    case 'approve':
      return 'Approve club'
    case 'accept':
      return 'Accept dispute'
    case 'reject':
      return item.kind === 'club_request' ? 'Reject club' : 'Reject dispute'
  }
}

const DECISION_LABEL: Record<ModerationAction, string> = {
  restore: 'Restored',
  remove: 'Removed',
  approve: 'Approved',
  reject: 'Rejected',
  accept: 'Accepted',
  suspend: 'Account suspended',
  ban: 'Account banned',
}

function concernedLabel(item: QueueItem): string {
  if (item.kind === 'club_request') return 'Requester'
  if (item.kind === 'no_show_dispute') return 'Participant'
  return item.subject.type === 'user' ? 'Reported user' : 'Author'
}

/** Riskli kararlar kırmızımsı görünür (UI-09). */
const DANGER: ModerationAction[] = ['remove', 'ban', 'reject']

interface CaseDetailProps {
  item: QueueItem
  /** Karar kaydedildi; `message` kullanıcıya gösterilir, liste yeniden yüklenir. */
  onDecided: (message: string) => void
}

/** Seçili kuyruk öğesi: içerik, neden, ilgili kullanıcı ve kararlar (US-30, US-31, US-33, US-45). */
export default function CaseDetail({ item, onDecided }: CaseDetailProps) {
  const reasonId = useId()
  const [reason, setReason] = useState('')
  const [reasonError, setReasonError] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [days, setDays] = useState(7)
  const user = item.concernedUser
  const open = item.status === 'open'
  const actions = item.availableActions.filter(
    (action) => (action !== 'suspend' && action !== 'ban') || user !== null,
  )

  async function submit(perform: () => Promise<string>) {
    setBusy(true)
    setError(null)
    try {
      onDecided(await perform())
    } catch (caught) {
      const fields = fieldErrorMap(toProblem(caught))
      if (fields.reason) setReasonError(fields.reason)
      else setError(fields.until ?? errorMessage(caught))
    }
    setBusy(false)
  }

  function decide(action: ModerationAction) {
    const invalid = validateReason(reason)
    setReasonError(invalid)
    if (invalid) return
    const text = reason.trim()
    void submit(async () => {
      if (action === 'suspend' || action === 'ban') {
        const result = await suspendUser(
          user!.id,
          action === 'ban'
            ? { type: 'permanent', reason: text }
            : { type: 'temporary', until: new Date(Date.now() + days * DAY_MS).toISOString(), reason: text },
        )
        const cancelled =
          result.cancelledListings > 0
            ? ` ${result.cancelledListings} upcoming listing(s) cancelled and participants notified.`
            : ''
        return (action === 'ban' ? 'Account banned.' : `Account suspended for ${days} days.`) + cancelled
      }
      if (item.kind === 'club_request') {
        await decideClubRequest(item.subject.id, action as 'approve' | 'reject', text)
        return action === 'approve' ? 'Club approved. The requester was notified.' : 'Club request rejected.'
      }
      if (item.kind === 'no_show_dispute') {
        await decideDispute(item.subject.id, action as 'accept' | 'reject', text)
        return action === 'accept' ? 'Dispute accepted.' : 'Dispute rejected.'
      }
      await decideCase(item.id, action as 'restore' | 'remove', text)
      if (action === 'remove') return 'Content removed. The author was notified.'
      return item.subject.type === 'user' ? 'Report dismissed.' : 'Content restored.'
    })
  }

  return (
    <article
      aria-labelledby={`${reasonId}-title`}
      className="grid content-start gap-4 rounded-card border bg-card p-6 text-card-foreground"
    >
      <div className="grid gap-2">
        <h2 id={`${reasonId}-title`} className="font-display text-2xl font-bold">
          {caseTitle(item)}
        </h2>
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone={open ? 'warn' : 'muted'}>{open ? 'Pending review' : 'Resolved'}</Badge>
          {item.kind !== 'no_show_dispute' && <Badge>{reasonLabel(item.reason)}</Badge>}
          <span className="text-xs text-muted-foreground">{formatDateTime(item.createdAt)}</span>
        </div>
      </div>

      {item.kind === 'flagged_content' && (
        <p className="text-sm">
          <span className="font-semibold">
            {item.source === 'keyword_fallback' ? 'Keyword flag:' : 'AI flag:'}
          </span>{' '}
          hidden automatically as “{reasonLabel(item.reason)}”
          {item.source ? ` (${sourceLabel(item.source)})` : ''}.
        </p>
      )}

      <div className="grid gap-1">
        <h3 className="text-sm font-semibold">
          {item.kind === 'club_request' ? 'Club request' : 'Content'}
        </h3>
        <p className="rounded-xl bg-muted px-4 py-3 text-sm break-words whitespace-pre-wrap">
          {item.subject.preview || 'This content is no longer available.'}
        </p>
      </div>

      {item.kind === 'no_show_dispute' && (
        <div className="grid gap-1">
          <h3 className="text-sm font-semibold">Explanation</h3>
          <p className="text-sm whitespace-pre-wrap">{item.reason}</p>
        </div>
      )}

      {item.kind === 'report' && (
        <div className="grid gap-2">
          <h3 className="text-sm font-semibold">Reports ({item.reportCount})</h3>
          <ul aria-label="Reports" className="grid gap-2">
            {item.reports.map((entry) => (
              <li key={entry.id} className="grid gap-0.5 rounded-xl border px-3 py-2 text-sm">
                <span className="flex flex-wrap items-baseline gap-x-2">
                  {entry.reporter ? (
                    <Link
                      to={`/users/${encodeURIComponent(entry.reporter.id)}`}
                      className="font-semibold underline-offset-2 hover:underline"
                    >
                      {entry.reporter.displayName}
                    </Link>
                  ) : (
                    <span className="font-semibold">Deleted user</span>
                  )}
                  <Badge>{reasonLabel(entry.reason)}</Badge>
                  <span className="text-xs text-muted-foreground">{formatDateTime(entry.createdAt)}</span>
                </span>
                {entry.comment && <span className="break-words whitespace-pre-wrap">{entry.comment}</span>}
              </li>
            ))}
          </ul>
        </div>
      )}

      {user && (
        <p className="text-sm">
          <span className="font-semibold">{concernedLabel(item)}:</span>{' '}
          <Link to={`/users/${encodeURIComponent(user.id)}`} className="underline-offset-2 hover:underline">
            {user.displayName}
          </Link>
        </p>
      )}

      {/* #170: açık ilan ve mesaj vakalarında panonun salt okunur görünümü. */}
      {canViewBoard(item) && <CaseConversation item={item} />}

      {item.kind === 'no_show_dispute' && open && (
        <Note>Dispute decisions need the ratings and trust update (#104) on the server.</Note>
      )}

      {error && <Alert>{error}</Alert>}

      {open && actions.length > 0 && (
        <div className="grid gap-3 border-t pt-4">
          <div className="grid gap-1.5">
            <label htmlFor={reasonId} className="text-sm font-semibold">
              Decision reason
            </label>
            <Textarea
              id={reasonId}
              value={reason}
              maxLength={REASON_MAX}
              rows={3}
              aria-invalid={reasonError !== null}
              aria-describedby={`${reasonId}-help`}
              onChange={(event) => {
                setReason(event.target.value)
                setReasonError(null)
              }}
            />
            <p id={`${reasonId}-help`} className="text-xs text-muted-foreground">
              {reasonError ? (
                <span className="font-semibold text-primary">{reasonError}</span>
              ) : (
                `Required. ${reason.trim().length}/${REASON_MAX} characters. Affected users are notified.`
              )}
            </p>
          </div>

          {actions.includes('suspend') && (
            <div className="grid gap-1.5 sm:max-w-56">
              <label htmlFor={`${reasonId}-days`} className="text-sm font-semibold">
                Suspension length
              </label>
              <Select
                id={`${reasonId}-days`}
                value={days}
                onChange={(event) => setDays(Number(event.target.value))}
              >
                {SUSPENSION_DAYS.map((value) => (
                  <option key={value} value={value}>
                    {value} {value === 1 ? 'day' : 'days'}
                  </option>
                ))}
              </Select>
            </div>
          )}

          <div className="grid gap-2 sm:grid-cols-2">
            {actions.map((action) => (
              <Button
                key={action}
                variant={action === 'approve' || action === 'accept' ? 'default' : 'outline'}
                className={DANGER.includes(action) ? 'border-primary/50 text-primary' : undefined}
                disabled={busy}
                onClick={() => decide(action)}
              >
                {actionLabel(action, item)}
              </Button>
            ))}
          </div>

          {(item.subject.type === 'listing' || item.subject.type === 'message') &&
            actions.includes('suspend') && (
              <Note>
                Suspending or banning the author does not close this case: decide on the content too
                (restore or remove), so the author is told what happened to it.
              </Note>
            )}
        </div>
      )}

      {!open && item.decision && (
        <div className="grid gap-1 border-t pt-4 text-sm">
          <p>
            <span className="font-semibold">Decision:</span> {DECISION_LABEL[item.decision]}
          </p>
          {item.decisionReason && (
            <p>
              <span className="font-semibold">Reason:</span> {item.decisionReason}
            </p>
          )}
        </div>
      )}

      {!open && user && (item.decision === 'suspend' || item.decision === 'ban') && (
        <ReinstateButton user={user} onDone={onDecided} onError={setError} />
      )}
    </article>
  )
}
