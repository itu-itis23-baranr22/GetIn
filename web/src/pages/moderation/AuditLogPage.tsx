import { useEffect, useState } from 'react'
import { Pager } from '@/components/moderation/parts'
import { Alert } from '@/components/ui/alert'
import { formatDateTime, getAuditLog, type AuditEntry, type Page } from '@/lib/moderation-api'
import { errorMessage } from '@/lib/problem'

const PAGE_SIZE = 20

/** Okunur işlem adı: `view_board` → "view board" (#170), diğerleri alt çizgisiz. */
function actionLabel(action: string): string {
  return action.replaceAll('_', ' ')
}

/** Moderatör işlem kaydı (NFR-20): salt okunur, en yeni önce. */
export default function AuditLogPage() {
  const [page, setPage] = useState(1)
  const [list, setList] = useState<Page<AuditEntry> | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    getAuditLog(page, PAGE_SIZE)
      .then((result) => {
        if (!active) return
        setList(result)
        setError(null)
      })
      .catch((caught: unknown) => active && setError(errorMessage(caught)))
    return () => {
      active = false
    }
  }, [page])

  return (
    <section aria-labelledby="audit-title" className="grid content-start gap-4 rounded-card border bg-card p-6 text-card-foreground">
      <h2 id="audit-title" className="font-display text-2xl font-bold">
        Audit log
      </h2>
      {error && <Alert>{error}</Alert>}
      {!list && !error && <p className="text-sm text-muted-foreground">Loading…</p>}
      {list && list.items.length === 0 && <p className="text-sm text-muted-foreground">No actions yet.</p>}
      {list && list.items.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase tracking-[0.12em] text-muted-foreground">
              <tr>
                <th className="py-2 pr-4 font-bold">Time</th>
                <th className="py-2 pr-4 font-bold">Moderator</th>
                <th className="py-2 pr-4 font-bold">Action</th>
                <th className="py-2 pr-4 font-bold">Target</th>
                <th className="py-2 font-bold">Reason</th>
              </tr>
            </thead>
            <tbody>
              {list.items.map((entry) => (
                <tr key={entry.id} className="border-t align-top">
                  <td className="py-2 pr-4 whitespace-nowrap">{formatDateTime(entry.createdAt)}</td>
                  <td className="py-2 pr-4">{entry.moderator?.displayName ?? '—'}</td>
                  <td className="py-2 pr-4 font-semibold whitespace-nowrap">{actionLabel(entry.action)}</td>
                  <td className="py-2 pr-4">{entry.targetType}</td>
                  {/* Uzun gerekçe (ör. "case <uuid>") tabloyu taşırmasın: kelime içinden de kırılır. */}
                  <td className="min-w-40 py-2 [overflow-wrap:anywhere] whitespace-pre-wrap">{entry.reason ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {list && <Pager page={page} pageSize={PAGE_SIZE} totalItems={list.totalItems} onPage={setPage} />}
    </section>
  )
}
