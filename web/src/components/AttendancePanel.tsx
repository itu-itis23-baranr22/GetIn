import { useEffect, useId, useState } from 'react'
import { Link } from 'react-router'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { formatStart } from '@/lib/listing-form'
import { errorMessage } from '@/lib/problem'
import {
  getAttendance,
  markAttendance,
  type Attendance,
  type AttendanceStatus,
} from '@/lib/ratings-api'

const STATUS_LABEL: Record<AttendanceStatus, string> = {
  attended: 'Attended',
  no_show: 'No-show',
  unmarked: 'Not marked',
}

function marksOf(attendance: Attendance): Record<string, AttendanceStatus> {
  return Object.fromEntries(attendance.entries.map((entry) => [entry.user.id, entry.status]))
}

/**
 * Organizatörün yoklaması (US-39; FR-33): etkinlik bitince 24 saat boyunca her onaylı katılımcı
 * "geldi" ya da "gelmedi" işaretlenir; işaretlenmeyenler gelmiş sayılır. Gelmedi işaretlenen
 * bildirim alır ve itiraz edebilir (US-45).
 */
export default function AttendancePanel({ listingId }: { listingId: string }) {
  const headingId = useId()
  const [attendance, setAttendance] = useState<Attendance | null>(null)
  const [marks, setMarks] = useState<Record<string, AttendanceStatus>>({})
  const [loadError, setLoadError] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    let active = true
    getAttendance(listingId)
      .then((next) => {
        if (!active) return
        setAttendance(next)
        setMarks(marksOf(next))
      })
      .catch((caught: unknown) => active && setLoadError(errorMessage(caught)))
    return () => {
      active = false
    }
  }, [listingId])

  const changes = (attendance?.entries ?? []).flatMap((entry) => {
    const mark = marks[entry.user.id]
    return mark && mark !== 'unmarked' && mark !== entry.status
      ? [{ userId: entry.user.id, status: mark }]
      : []
  })

  async function save() {
    setSaving(true)
    setError(null)
    setMessage(null)
    try {
      const next = await markAttendance(listingId, changes)
      setAttendance(next)
      setMarks(marksOf(next))
      setMessage('Attendance saved.')
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setSaving(false)
    }
  }

  return (
    <section
      aria-labelledby={headingId}
      className="grid gap-4 rounded-card border bg-card p-6 text-card-foreground"
    >
      <h2 id={headingId} className="font-display text-2xl font-bold tracking-tight">
        Attendance
      </h2>
      {loadError && <Alert>{loadError}</Alert>}
      {!attendance && !loadError && <p className="text-sm text-muted-foreground">Loading…</p>}
      {attendance && attendance.entries.length === 0 && (
        <p className="text-sm text-muted-foreground">Nobody joined this activity.</p>
      )}
      {attendance && attendance.entries.length > 0 && attendance.finalized && (
        <>
          <p className="text-sm text-muted-foreground">Attendance is final.</p>
          <ul className="grid gap-2 text-sm">
            {attendance.entries.map((entry) => (
              <li key={entry.user.id} className="flex flex-wrap justify-between gap-2">
                <Link
                  to={`/users/${entry.user.id}`}
                  className="font-medium underline-offset-4 hover:underline"
                >
                  {entry.user.displayName}
                </Link>
                <span>{STATUS_LABEL[entry.status]}</span>
              </li>
            ))}
          </ul>
        </>
      )}
      {attendance && attendance.entries.length > 0 && !attendance.finalized && (
        <>
          <p className="text-sm text-muted-foreground">
            Mark who came by {formatStart(attendance.windowClosesAt)}. Anyone you do not mark
            counts as attended. People marked as a no-show are notified and can dispute it.
          </p>
          {error && <Alert>{error}</Alert>}
          {message && <p className="text-sm font-medium text-secondary">{message}</p>}
          <ul className="grid gap-3">
            {attendance.entries.map((entry) => (
              <li key={entry.user.id}>
                <fieldset className="flex flex-wrap items-center justify-between gap-3 text-sm">
                  <legend className="sr-only">{entry.user.displayName}</legend>
                  <Link
                    to={`/users/${entry.user.id}`}
                    className="font-medium underline-offset-4 hover:underline"
                  >
                    {entry.user.displayName}
                  </Link>
                  <span className="flex gap-4">
                    {(['attended', 'no_show'] as const).map((status) => (
                      <label key={status} className="flex items-center gap-2">
                        <input
                          type="radio"
                          name={`${headingId}-${entry.user.id}`}
                          checked={marks[entry.user.id] === status}
                          onChange={() =>
                            setMarks((current) => ({ ...current, [entry.user.id]: status }))
                          }
                        />
                        {STATUS_LABEL[status]}
                      </label>
                    ))}
                  </span>
                </fieldset>
              </li>
            ))}
          </ul>
          <div>
            <Button type="button" onClick={save} disabled={saving || changes.length === 0}>
              {saving ? 'Saving…' : 'Save attendance'}
            </Button>
          </div>
        </>
      )}
    </section>
  )
}
