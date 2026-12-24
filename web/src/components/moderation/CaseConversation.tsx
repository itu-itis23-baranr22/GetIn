import { useId, useState } from 'react'
import { Link } from 'react-router'
import { Badge } from '@/components/moderation/parts'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  formatDateTime,
  getCaseBoard,
  type CaseBoard,
  type CaseBoardMessage,
  type QueueItem,
} from '@/lib/moderation-api'
import { errorMessage, toProblem } from '@/lib/problem'
import { cn } from '@/lib/utils'

// #170: moderatör, açık vakanın ilan panosunu salt okunur görür. Her başarılı istek işlem kaydına
// yazıldığı için istek yalnızca düğmeye basılınca atılır: otomatik yükleme, yoklama ya da otomatik
// tekrar deneme yok; kapatıp açınca eldeki veri kullanılır.

type Load =
  | { caseId: string; kind: 'loading' }
  | { caseId: string; kind: 'error'; message: string }
  | { caseId: string; kind: 'ok'; board: CaseBoard; more: 'idle' | 'loading' | { error: string } }

/** Sunucu hatasını moderatörün anlayacağı cümleye çevirir. */
function boardError(error: unknown): string {
  const problem = toProblem(error)
  if (problem?.code === 'CASE_CLOSED') {
    return 'This case has already been decided, so its conversation can no longer be opened. Reload the queue to see the decision.'
  }
  if (problem?.status === 403) return 'Only moderators can open the conversation of a case.'
  if (problem?.status === 404) {
    return problem.detail ?? 'This case has no message board to show.'
  }
  return errorMessage(error)
}

/** Vurgulanan mesajın metin etiketi: yalnızca renge güvenilmez. */
function highlightLabel(item: QueueItem): string {
  if (item.kind === 'report') return 'Reported message'
  return item.source === 'keyword_fallback' ? 'Flagged by keyword filter' : 'Flagged by AI'
}

function statusLabel(message: CaseBoardMessage): string | null {
  switch (message.status) {
    case 'deleted':
      return message.deletedAt ? `Deleted ${formatDateTime(message.deletedAt)}` : 'Deleted'
    case 'hidden':
      return 'Hidden, under review'
    case 'removed':
      return 'Removed by a moderator'
    case 'visible':
      return null
  }
}

function ConversationMessage({ message, item }: { message: CaseBoardMessage; item: QueueItem }) {
  const status = statusLabel(message)
  return (
    <li
      className={cn(
        'grid gap-1 rounded-xl border px-3 py-2 text-sm',
        message.status !== 'visible' && 'border-dashed',
        message.highlighted && 'border-2 border-solid border-primary bg-primary/5',
      )}
    >
      {message.highlighted && (
        <span className="text-xs font-bold tracking-[0.12em] text-primary uppercase">{highlightLabel(item)}</span>
      )}
      <span className="flex flex-wrap items-baseline gap-x-2">
        {message.author ? (
          <Link
            to={`/users/${encodeURIComponent(message.author.id)}`}
            className="font-semibold underline-offset-2 hover:underline"
          >
            {message.author.displayName}
          </Link>
        ) : (
          <span className="font-semibold">Deleted user</span>
        )}
        <time dateTime={message.createdAt} className="text-xs text-muted-foreground">
          {formatDateTime(message.createdAt)}
        </time>
        {status && <Badge tone="warn">{status}</Badge>}
      </span>
      <p className="break-words whitespace-pre-wrap">{message.body}</p>
    </li>
  )
}

/** "View conversation" düğmesi ve açık vakanın salt okunur panosu (#170, FR-48, NFR-20). */
export default function CaseConversation({ item }: { item: QueueItem }) {
  const id = useId()
  const [load, setLoad] = useState<Load | null>(null)
  const [open, setOpen] = useState(false)
  // Başka vakanın (geç gelen) yanıtı bu vakada gösterilmez.
  const current = load?.caseId === item.id ? load : null

  async function fetchFirstPage() {
    const caseId = item.id
    setLoad({ caseId, kind: 'loading' })
    try {
      const board = await getCaseBoard(caseId)
      setLoad((prev) => (prev?.caseId === caseId ? { caseId, kind: 'ok', board, more: 'idle' } : prev))
    } catch (caught) {
      setLoad((prev) => (prev?.caseId === caseId ? { caseId, kind: 'error', message: boardError(caught) } : prev))
    }
  }

  async function fetchMore() {
    if (current?.kind !== 'ok' || !current.board.nextCursor) return
    const { caseId, board } = current
    setLoad({ ...current, more: 'loading' })
    try {
      const next = await getCaseBoard(caseId, board.nextCursor)
      setLoad((prev) => {
        if (prev?.caseId !== caseId || prev.kind !== 'ok') return prev
        const seen = new Set(prev.board.items.map((message) => message.id))
        return {
          ...prev,
          more: 'idle',
          board: {
            ...prev.board,
            items: [...prev.board.items, ...next.items.filter((message) => !seen.has(message.id))],
            nextCursor: next.nextCursor,
          },
        }
      })
    } catch (caught) {
      setLoad((prev) =>
        prev?.caseId === caseId && prev.kind === 'ok' ? { ...prev, more: { error: boardError(caught) } } : prev,
      )
    }
  }

  function toggle() {
    if (open) {
      setOpen(false)
      return
    }
    setOpen(true)
    // Eldeki veri (ya da süren istek) varsa yeniden istenmez; hata sonrası tekrar "Try again" ile.
    if (!current) void fetchFirstPage()
  }

  const board = current?.kind === 'ok' ? current.board : null
  const highlightedAny = board?.items.some((message) => message.highlighted) ?? false

  return (
    <div className="grid gap-3 border-t pt-4">
      <div className="grid gap-1.5">
        <Button
          variant="outline"
          className="justify-self-start"
          aria-expanded={open}
          aria-controls={open ? `${id}-panel` : undefined}
          aria-describedby={`${id}-audit`}
          onClick={toggle}
        >
          {open ? 'Hide conversation' : 'View conversation'}
        </Button>
        <p id={`${id}-audit`} className="text-xs text-muted-foreground">
          Opening the conversation is recorded in the audit log.
        </p>
      </div>

      {open && (
        <section id={`${id}-panel`} aria-labelledby={`${id}-title`} className="grid gap-3">
          <div className="grid gap-0.5">
            <h3 id={`${id}-title`} className="text-sm font-semibold">
              Conversation{board ? ` · ${board.listing.title}` : ''}
            </h3>
            <p className="text-xs text-muted-foreground">
              Read only. Deleted, hidden and removed messages are shown with their status.
            </p>
          </div>

          {(!current || current.kind === 'loading') && (
            <p role="status" className="text-sm text-muted-foreground">
              Loading the conversation…
            </p>
          )}

          {current?.kind === 'error' && (
            <div className="grid gap-2">
              <Alert>{current.message}</Alert>
              <Button variant="outline" size="sm" className="justify-self-start" onClick={() => void fetchFirstPage()}>
                Try again
              </Button>
            </div>
          )}

          {board && board.items.length === 0 && (
            <p className="text-sm text-muted-foreground">No messages on this board yet.</p>
          )}

          {board && board.items.length > 0 && (
            <>
              {item.subject.type === 'listing' && !highlightedAny && (
                <p className="text-xs text-muted-foreground">
                  This case is about the listing, so no single message is highlighted.
                </p>
              )}
              <ol aria-label="Conversation messages" className="grid max-h-[32rem] gap-2 overflow-y-auto">
                {board.items.map((message) => (
                  <ConversationMessage key={message.id} message={message} item={item} />
                ))}
              </ol>
            </>
          )}

          {current?.kind === 'ok' && typeof current.more === 'object' && <Alert>{current.more.error}</Alert>}

          {board?.nextCursor && current?.kind === 'ok' && (
            <Button
              variant="outline"
              size="sm"
              className="justify-self-start"
              disabled={current.more === 'loading'}
              onClick={() => void fetchMore()}
            >
              {current.more === 'loading' ? 'Loading…' : typeof current.more === 'object' ? 'Try again' : 'Load more'}
            </Button>
          )}
        </section>
      )}
    </div>
  )
}
