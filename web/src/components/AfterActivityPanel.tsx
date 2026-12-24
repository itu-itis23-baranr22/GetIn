import { useEffect, useId, useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { formatStart } from '@/lib/listing-form'
import type { ListingDetail, UserSummary } from '@/lib/listings-api'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'
import { trustLabel } from '@/lib/profile'
import {
  DISPUTE_MAX,
  DISPUTE_MIN,
  disputeNoShow,
  getAttendance,
  getRatingTasks,
  markAttendance,
  rateAttendee,
  type Attendance,
  type AttendanceStatus,
  type RatingTasks,
} from '@/lib/ratings-api'

type Load<T> = { kind: 'ok'; data: T } | { kind: 'error'; message: string; code?: string }

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section
      aria-label={title}
      className="grid gap-3 rounded-card border bg-card p-5 text-card-foreground"
    >
      <h2 className="text-xs font-bold tracking-[0.12em] text-muted-foreground uppercase">{title}</h2>
      {children}
    </section>
  )
}

function Person({ user }: { user: UserSummary }) {
  return (
    <span className="flex flex-wrap items-center gap-2">
      <Link to={`/users/${user.id}`} className="font-medium underline-offset-4 hover:underline">
        {user.displayName}
      </Link>
      <span className="text-xs text-muted-foreground">{trustLabel(user.trust)}</span>
    </span>
  )
}

/**
 * `key` değişince ve `reload` çağrılınca yükler. Eski yanıt (başka anahtarın ya da önceki isteğin)
 * yenisinin üzerine yazılmaz.
 */
function useLoad<T>(key: string, load: () => Promise<T>) {
  const [state, setState] = useState<{ key: string; value: Load<T> } | null>(null)
  const [token, setToken] = useState(0)
  useEffect(() => {
    let active = true
    load()
      .then((data): Load<T> => ({ kind: 'ok', data }))
      .catch((error: unknown): Load<T> => ({
        kind: 'error',
        message: errorMessage(error),
        code: toProblem(error)?.code,
      }))
      .then((value) => active && setState({ key: `${key}|${token}`, value }))
    return () => {
      active = false
    }
    // `load` her render'da yeni bir işlev; ne yükleneceğini `key` belirler.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, token])
  const stamp = `${key}|${token}`
  return {
    value: state?.key === stamp ? state.value : null,
    set: (value: Load<T>) => setState({ key: stamp, value }),
    reload: () => setToken((value) => value + 1),
  }
}

// ───────── yoklama (US-39) ─────────

type Mark = Exclude<AttendanceStatus, 'unmarked'>

function AttendancePanel({ listingId }: { listingId: string }) {
  const attendance = useLoad(listingId, () => getAttendance(listingId))
  const [marks, setMarks] = useState<Record<string, Mark>>({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)

  if (!attendance.value) {
    return (
      <p role="status" className="text-sm text-muted-foreground">
        Loading attendance…
      </p>
    )
  }
  if (attendance.value.kind === 'error') {
    return (
      <Section title="Attendance">
        <Alert>{attendance.value.message}</Alert>
      </Section>
    )
  }
  const data: Attendance = attendance.value.data

  if (data.entries.length === 0) {
    return (
      <Section title="Attendance">
        <p className="text-sm text-muted-foreground">Nobody had joined this activity.</p>
      </Section>
    )
  }

  const current = (userId: string, status: AttendanceStatus): AttendanceStatus =>
    marks[userId] ?? status
  const changed = data.entries.filter(
    (entry) => marks[entry.user.id] !== undefined && marks[entry.user.id] !== entry.status,
  )

  async function save() {
    if (busy || changed.length === 0) return
    setBusy(true)
    setError(null)
    setSaved(false)
    try {
      const next = await markAttendance(
        listingId,
        changed.map((entry) => ({ userId: entry.user.id, status: marks[entry.user.id]! })),
      )
      attendance.set({ kind: 'ok', data: next })
      setMarks({})
      setSaved(true)
    } catch (caught) {
      const problem = toProblem(caught)
      setError(errorMessage(caught))
      // Pencere bu arada kapandıysa güncel (kesinleşmiş) hâli göster.
      if (problem?.code === 'ATTENDANCE_WINDOW_CLOSED') attendance.reload()
    } finally {
      setBusy(false)
    }
  }

  return (
    <Section title="Attendance">
      {error && <Alert>{error}</Alert>}
      {saved && <p role="status" className="text-sm">Attendance saved.</p>}
      <p className="text-sm text-muted-foreground">
        {data.finalized
          ? 'Attendance is final.'
          : `Mark who came until ${formatStart(data.windowClosesAt)}. People you do not mark count as attended. A no-show is told and can dispute it.`}
      </p>
      <ul className="grid gap-3">
        {data.entries.map((entry) => {
          const status = current(entry.user.id, entry.status)
          return (
            <li key={entry.user.id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
              <Person user={entry.user} />
              {data.finalized ? (
                <span className="text-muted-foreground">
                  {entry.status === 'no_show' ? 'No-show' : 'Attended'}
                </span>
              ) : (
                <span role="group" aria-label={`Attendance of ${entry.user.displayName}`} className="flex gap-2">
                  {(['attended', 'no_show'] as const).map((value) => (
                    <Button
                      key={value}
                      size="sm"
                      variant={status === value ? 'default' : 'outline'}
                      aria-pressed={status === value}
                      disabled={busy}
                      onClick={() => {
                        setSaved(false)
                        setMarks((previous) => ({ ...previous, [entry.user.id]: value }))
                      }}
                    >
                      {value === 'attended' ? 'Attended' : 'No-show'}
                    </Button>
                  ))}
                </span>
              )}
            </li>
          )
        })}
      </ul>
      {!data.finalized && (
        <Button className="justify-self-start" disabled={busy || changed.length === 0} onClick={save}>
          {busy ? 'Saving…' : 'Save attendance'}
        </Button>
      )}
    </Section>
  )
}

// ───────── no-show itirazı (US-45) ─────────

function DisputeForm({ listingId, markedNoShow }: { listingId: string; markedNoShow: boolean }) {
  const fieldId = useId()
  const [open, setOpen] = useState(markedNoShow)
  const [text, setText] = useState('')
  const [fieldError, setFieldError] = useState<string | undefined>()
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState<string | null>(null)

  if (done) return <p role="status" className="text-sm">{done}</p>
  if (!open) {
    return (
      <Button variant="ghost" size="sm" className="justify-self-start" onClick={() => setOpen(true)}>
        Marked as a no-show by mistake?
      </Button>
    )
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const explanation = text.trim()
    if (explanation.length < DISPUTE_MIN || explanation.length > DISPUTE_MAX) {
      setFieldError(`Write between ${DISPUTE_MIN} and ${DISPUTE_MAX} characters.`)
      return
    }
    setBusy(true)
    setFieldError(undefined)
    setError(null)
    try {
      await disputeNoShow(listingId, explanation)
      setDone('Your dispute was sent to the moderators. You will be notified of their decision.')
    } catch (caught) {
      const problem = toProblem(caught)
      const fields = fieldErrorMap(problem)
      if (fields.explanation) setFieldError(fields.explanation)
      else if (problem?.code === 'DISPUTE_ALREADY_EXISTS') setDone(problem.detail ?? errorMessage(caught))
      else setError(errorMessage(caught))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="grid gap-2">
      {markedNoShow && (
        <p className="text-sm">
          The organizer marked you as a no-show, so you cannot rate or be rated for this activity.
          If you were there, tell the moderators what happened.
        </p>
      )}
      {error && <Alert>{error}</Alert>}
      <label htmlFor={fieldId} className="text-sm font-medium">
        Dispute the no-show marking
      </label>
      <textarea
        id={fieldId}
        rows={3}
        value={text}
        onChange={(event) => setText(event.target.value)}
        aria-invalid={fieldError ? true : undefined}
        className="w-full rounded-xl border bg-card px-4 py-3 text-sm text-card-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring aria-invalid:border-primary"
      />
      <p className="text-xs text-muted-foreground">
        {text.trim().length} / {DISPUTE_MAX} characters.
      </p>
      {fieldError && <p className="text-xs text-primary">{fieldError}</p>}
      <Button type="submit" size="sm" className="justify-self-start" disabled={busy}>
        {busy ? 'Sending…' : 'Send dispute'}
      </Button>
    </form>
  )
}

// ───────── puanlama (US-24) ─────────

function StarPicker({
  name,
  value,
  disabled,
  onChange,
}: {
  name: string
  value: number
  disabled: boolean
  onChange: (stars: number) => void
}) {
  return (
    <span role="group" aria-label={`Stars for ${name}`} className="flex gap-1">
      {[1, 2, 3, 4, 5].map((stars) => (
        <button
          key={stars}
          type="button"
          disabled={disabled}
          aria-label={`${stars} ${stars === 1 ? 'star' : 'stars'}`}
          aria-pressed={value === stars}
          onClick={() => onChange(stars)}
          className={`text-xl leading-none transition-[color,scale] ease-out motion-safe:active:scale-90 ${stars <= value ? 'text-primary' : 'text-muted-foreground'} disabled:opacity-50`}
        >
          {stars <= value ? '★' : '☆'}
        </button>
      ))}
    </span>
  )
}

function RatingPanel({ listingId, isOrganizer }: { listingId: string; isOrganizer: boolean }) {
  // Pencerenin kapanıp kapanmadığı yanıt geldiği anda hesaplanır (render saf kalsın).
  // Tarayıcı saati sunucudan ilerideyse sunucunun `windowOpen: true` kararı önceliklidir.
  const tasks = useLoad(listingId, async () => {
    const data = await getRatingTasks(listingId)
    const closed =
      !data.windowOpen &&
      data.windowClosesAt !== null &&
      Date.parse(data.windowClosesAt) <= Date.now()
    return { ...data, closed }
  })
  const [stars, setStars] = useState<Record<string, number>>({})
  const [busyFor, setBusyFor] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  if (!tasks.value) {
    return (
      <p role="status" className="text-sm text-muted-foreground">
        Loading ratings…
      </p>
    )
  }
  if (tasks.value.kind === 'error') {
    // Katılımcıyken puanlayamıyorsa organizatör onu no-show işaretlemiştir (FR-34.3).
    if (tasks.value.code === 'NOT_AN_ATTENDEE' && !isOrganizer) {
      return (
        <Section title="Ratings">
          <DisputeForm listingId={listingId} markedNoShow />
        </Section>
      )
    }
    return (
      <Section title="Ratings">
        <Alert>{tasks.value.message}</Alert>
      </Section>
    )
  }

  const data: RatingTasks & { closed: boolean } = tasks.value.data
  // Etkinlik gerçekleşmediyse (ör. kimse katılmadı) puanlama yok.
  if (data.windowClosesAt === null) return null

  async function rate(userId: string) {
    const value = stars[userId]
    if (!value || busyFor) return
    setBusyFor(userId)
    setError(null)
    try {
      await rateAttendee(listingId, userId, value)
      markRated(userId)
    } catch (caught) {
      const problem = toProblem(caught)
      if (problem?.code === 'ALREADY_RATED') markRated(userId)
      else {
        setError(errorMessage(caught))
        if (problem?.code === 'RATING_WINDOW_CLOSED') tasks.reload()
      }
    } finally {
      setBusyFor(null)
    }
  }

  function markRated(userId: string) {
    tasks.set({
      kind: 'ok',
      data: {
        ...data,
        attendees: data.attendees.map((item) =>
          item.user.id === userId ? { ...item, ratedByMe: true } : item,
        ),
      },
    })
  }

  return (
    <Section title="Ratings">
      {error && <Alert>{error}</Alert>}
      {data.closed ? (
        <p className="text-sm text-muted-foreground">
          The rating window closed on {formatStart(data.windowClosesAt)}.
        </p>
      ) : !data.windowOpen ? (
        <>
          <p className="text-sm text-muted-foreground">
            Rating opens when attendance is final, 24 hours after the activity ends. It stays open
            until {formatStart(data.windowClosesAt)}.
          </p>
          {!isOrganizer && <DisputeForm listingId={listingId} markedNoShow={false} />}
        </>
      ) : data.attendees.length === 0 ? (
        <p className="text-sm text-muted-foreground">There is nobody else to rate.</p>
      ) : (
        <>
          <p className="text-sm text-muted-foreground">
            Rate the others with 1 to 5 stars until {formatStart(data.windowClosesAt)}. Nobody sees
            single ratings; they count towards trust scores when the window closes.
          </p>
          <ul className="grid gap-3">
            {data.attendees.map(({ user, ratedByMe }) => (
              <li key={user.id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
                <Person user={user} />
                {ratedByMe ? (
                  // Yalnızca şimdi puanlanan belirir; sayfa açılırken zaten puanlı olanlar yerinde durur.
                  <span className={`text-muted-foreground ${stars[user.id] ? 'animate-enter' : ''}`}>
                    ✓ Rated
                  </span>
                ) : (
                  <span className="flex flex-wrap items-center gap-2">
                    <StarPicker
                      name={user.displayName}
                      value={stars[user.id] ?? 0}
                      disabled={busyFor !== null}
                      onChange={(value) => setStars((previous) => ({ ...previous, [user.id]: value }))}
                    />
                    <Button
                      size="sm"
                      disabled={!stars[user.id] || busyFor !== null}
                      aria-label={`Rate ${user.displayName}`}
                      onClick={() => rate(user.id)}
                    >
                      {busyFor === user.id ? 'Sending…' : 'Rate'}
                    </Button>
                  </span>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </Section>
  )
}

/**
 * Etkinlik bittikten sonra ilan detayında (US-24, US-39, US-45): organizatör yoklama alır, katılımcılar
 * birbirini puanlar, no-show işaretlenen itiraz eder. Yalnızca organizatör ve onaylı katılımcılar görür.
 */
export default function AfterActivityPanel({ listing }: { listing: ListingDetail }) {
  const { role } = listing.viewer
  if (listing.status !== 'completed' || (role !== 'organizer' && role !== 'participant')) return null
  const isOrganizer = role === 'organizer'
  return (
    <div className="grid gap-4">
      {isOrganizer && <AttendancePanel listingId={listing.id} />}
      <RatingPanel listingId={listing.id} isOrganizer={isOrganizer} />
    </div>
  )
}
