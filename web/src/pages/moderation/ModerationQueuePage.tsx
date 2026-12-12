import { useEffect, useState } from 'react'
import CaseDetail from '@/components/moderation/CaseDetail'
import { Badge, Pager, Select } from '@/components/moderation/parts'
import { Alert } from '@/components/ui/alert'
import {
  caseTitle,
  formatDateTime,
  getQueue,
  KIND_LABEL,
  reasonLabel,
  type Page,
  type QueueItem,
  type QueueKind,
  type QueueStatus,
} from '@/lib/moderation-api'
import { errorMessage } from '@/lib/problem'
import { cn } from '@/lib/utils'

const PAGE_SIZE = 20
const KINDS = Object.keys(KIND_LABEL) as QueueKind[]

type Load =
  | { key: string; kind: 'ok'; page: Page<QueueItem> }
  | { key: string; kind: 'error'; message: string }

function summary(item: QueueItem): string {
  if (item.kind === 'club_request') return item.subject.preview.split('\n')[0] || 'Club request'
  if (item.kind === 'no_show_dispute') return 'Attendance decision'
  const reports = item.kind === 'report' && item.reportCount > 1 ? ` · ${item.reportCount} reports` : ''
  return reasonLabel(item.reason) + reports
}

/** Moderasyon kuyruğu (US-30): şikayetler, AI işaretleri, kulüp istekleri ve itirazlar, eskiden yeniye. */
export default function ModerationQueuePage() {
  const [kind, setKind] = useState<QueueKind | null>(null)
  const [status, setStatus] = useState<QueueStatus>('open')
  const [page, setPage] = useState(1)
  const [version, setVersion] = useState(0)
  const [load, setLoad] = useState<Load | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  // Karar sonrası yenilemede (version) anahtar aynı kalır: liste ekrandan silinmez.
  const key = `${kind}|${status}|${page}`

  useEffect(() => {
    let active = true
    getQueue({ kind, status, page, pageSize: PAGE_SIZE })
      .then((result): Load => ({ key, kind: 'ok', page: result }))
      .catch((error: unknown): Load => ({ key, kind: 'error', message: errorMessage(error) }))
      .then((next) => active && setLoad(next))
    return () => {
      active = false
    }
  }, [kind, status, page, version, key])

  // Eski filtrenin sonucu yenisi gelene kadar gösterilmez.
  const current = load?.key === key ? load : null
  const items = current?.kind === 'ok' ? current.page.items : []
  const selected = items.find((item) => item.id === selectedId) ?? null

  function changeFilter(next: () => void) {
    next()
    setPage(1)
    setSelectedId(null)
    setMessage(null)
  }

  function decided(text: string) {
    setMessage(text)
    setVersion((value) => value + 1)
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
      <section aria-labelledby="queue-title" className="grid content-start gap-4 rounded-card border bg-card p-6 text-card-foreground">
        <div className="grid gap-1">
          <h2 id="queue-title" className="font-display text-2xl font-bold">
            Queue
          </h2>
          <p className="text-sm text-muted-foreground">Filter by case type and status. Oldest first.</p>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="grid gap-1.5">
            <label htmlFor="queue-kind" className="text-sm font-semibold">
              Type
            </label>
            <Select
              id="queue-kind"
              value={kind ?? ''}
              onChange={(event) => changeFilter(() => setKind((event.target.value || null) as QueueKind | null))}
            >
              <option value="">All case types</option>
              {KINDS.map((value) => (
                <option key={value} value={value}>
                  {KIND_LABEL[value]}
                </option>
              ))}
            </Select>
          </div>
          <div className="grid gap-1.5">
            <label htmlFor="queue-status" className="text-sm font-semibold">
              Status
            </label>
            <Select
              id="queue-status"
              value={status}
              onChange={(event) => changeFilter(() => setStatus(event.target.value as QueueStatus))}
            >
              <option value="open">Pending</option>
              <option value="resolved">Resolved</option>
            </Select>
          </div>
        </div>

        {message && (
          <p role="status" className="rounded-xl bg-muted px-4 py-3 text-sm font-semibold">
            {message}
          </p>
        )}
        {!current && <p className="text-sm text-muted-foreground">Loading…</p>}
        {current?.kind === 'error' && <Alert>{current.message}</Alert>}
        {current?.kind === 'ok' && items.length === 0 && (
          <p className="text-sm text-muted-foreground">
            {status === 'open' ? 'Nothing to review.' : 'No resolved cases.'}
          </p>
        )}
        {items.length > 0 && (
          <ul aria-label="Moderation cases" className="grid gap-2">
            {items.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  aria-pressed={item.id === selectedId}
                  onClick={() => {
                    setSelectedId(item.id)
                    setMessage(null)
                  }}
                  className={cn(
                    'grid w-full gap-1 rounded-xl border px-4 py-3 text-left transition-colors hover:bg-muted',
                    item.id === selectedId && 'border-primary bg-primary/5',
                  )}
                >
                  <span className="flex items-center justify-between gap-2">
                    <span className="font-semibold">{caseTitle(item)}</span>
                    <Badge tone={item.status === 'open' ? 'warn' : 'muted'}>
                      {item.status === 'open' ? 'Pending' : 'Resolved'}
                    </Badge>
                  </span>
                  <span className="text-sm text-muted-foreground">
                    {summary(item)} · {formatDateTime(item.createdAt)}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
        {current?.kind === 'ok' && (
          <Pager
            page={page}
            pageSize={PAGE_SIZE}
            totalItems={current.page.totalItems}
            onPage={(next) => {
              setPage(next)
              setSelectedId(null)
            }}
          />
        )}
      </section>

      {selected ? (
        <CaseDetail key={selected.id} item={selected} onDecided={decided} />
      ) : (
        <p className="self-start rounded-card border border-dashed p-6 text-sm text-muted-foreground">
          Select a case to see its details and decide.
        </p>
      )}
    </div>
  )
}
