import { useCallback, useEffect, useId, useState, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import PageLoader from '@/components/PageLoader'
import ReportDialog from '@/components/ReportDialog'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { useMessageBoard } from '@/hooks/useMessageBoard'
import {
  isDeletable,
  nextDeleteDeadline,
  validateMessage,
  type BoardListing,
  type BoardMessage,
} from '@/lib/board-api'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'
import { cn } from '@/lib/utils'

interface MessageBoardProps {
  listingId: string
  /**
   * Verilirse pano bu ilanın detay sayfasına gömülüdür: ilan başlığı yerine "Message board" başlıklı
   * bir bölüm olarak çizilir. Verilmezse (`/board` sayfası) ilanı kendisi yükler.
   */
  listing?: BoardListing
}

const DENIED = 'Only the organizer and approved participants can see the message board.'

/** setTimeout'un kabul ettiği en uzun bekleme (~24,8 gün); daha uzunsa bu kadar beklenip yeniden kurulur. */
const MAX_TIMER_MS = 2 ** 31 - 1

/** İlanın mesaj panosu (UI-06; US-23, US-37). Giriş yapmış kullanıcı gerektirir. */
export default function MessageBoard({ listingId, listing }: MessageBoardProps) {
  return <Board key={listingId} listingId={listingId} listing={listing} />
}

function EmbeddedSection({ children }: { children: ReactNode }) {
  return (
    <section
      aria-label="Message board"
      className="grid gap-3 rounded-card border bg-card p-5 text-card-foreground"
    >
      <h2 className="text-xs font-bold tracking-[0.12em] text-muted-foreground uppercase">
        Message board
      </h2>
      {children}
    </section>
  )
}

function Board({ listingId, listing: pageListing }: MessageBoardProps) {
  const { user } = useAuth()
  const embedded = pageListing !== undefined
  const { state, retry, send, remove } = useMessageBoard(listingId, !embedded)
  const [now, setNow] = useState(() => Date.now())
  // Sunucunun DELETE_WINDOW_PASSED ile reddettiği mesajlar: düğme kalkar, hata mesajı kalır.
  const [windowPassed, setWindowPassed] = useState<ReadonlySet<string>>(() => new Set())
  const loaded = state.phase === 'ready' ? state.messages : null
  // Pano açılırken yüklenen mesajlar yerinde durur; yalnızca sonradan gelenler belirerek eklenir.
  const [initialIds, setInitialIds] = useState<ReadonlySet<string> | null>(null)
  if (loaded && !initialIds) setInitialIds(new Set(loaded.map((message) => message.id)))

  // #164: silme süresi sayfa açıkken dolarsa düğme kendiliğinden kalkar. Yoklama (changedSince)
  // süresi dolan mesajı yeniden göndermez; bu yüzden en yakın süre sonuna zamanlayıcı kurulur.
  useEffect(() => {
    if (!loaded) return
    // `now`'a göre bakılır: süre veri yüklenirken dolduysa bekleme 0 olur ve hemen güncellenir.
    const deadline = nextDeleteDeadline(loaded, now)
    if (deadline === null) return
    const wait = Math.min(Math.max(deadline - Date.now(), 0), MAX_TIMER_MS)
    const timer = setTimeout(() => setNow(Date.now()), wait)
    return () => clearTimeout(timer)
  }, [loaded, now])

  const removeWithinWindow = useCallback(
    async (message: BoardMessage) => {
      try {
        await remove(message)
      } catch (error) {
        if (toProblem(error)?.code === 'DELETE_WINDOW_PASSED') {
          setWindowPassed((previous) => new Set(previous).add(message.id))
        }
        throw error // MessageItem API'nin mesajını gösterir.
      }
    },
    [remove],
  )

  if (!user || state.phase === 'loading') {
    return embedded ? (
      <EmbeddedSection>
        <p role="status" className="text-sm text-muted-foreground">
          Loading messages…
        </p>
      </EmbeddedSection>
    ) : (
      <PageLoader />
    )
  }
  if (state.phase === 'denied') {
    if (embedded) {
      return (
        <EmbeddedSection>
          {state.reason ? (
            <Alert>{state.reason}</Alert>
          ) : (
            <p className="text-sm text-muted-foreground">{DENIED}</p>
          )}
        </EmbeddedSection>
      )
    }
    return <Alert>{state.reason ?? DENIED}</Alert>
  }
  if (state.phase === 'failed') {
    const alert = <RetryAlert message={state.error} onRetry={state.retryable ? retry : undefined} />
    return embedded ? <EmbeddedSection>{alert}</EmbeddedSection> : alert
  }

  const { messages, pollError } = state
  const listing = pageListing ?? state.listing! // gömülü değilse hook yükler
  // Gövdesi gizlenen mesajı (incelemede ya da kaldırılmış) yalnızca yazarı, etiketiyle görür.
  const shown = messages.filter((message) => message.body !== null || message.author?.id === user.id)

  const content = (
    <>
      {pollError && <RetryAlert message={pollError} onRetry={retry} />}

      <div role="log" aria-label="Messages">
        {shown.length === 0 ? (
          <p className="text-sm text-muted-foreground">No messages yet.</p>
        ) : (
          <ul className="grid gap-5">
            {shown.map((message) => (
              <MessageItem
                key={message.id}
                message={message}
                own={message.author?.id === user.id}
                byOrganizer={message.author?.id === listing.organizer.id}
                arrived={initialIds !== null && !initialIds.has(message.id)}
                onDelete={
                  // #164: yetki ve süre sunucudan gelir (canDelete, deletableUntil).
                  isDeletable(message, now) && !windowPassed.has(message.id)
                    ? removeWithinWindow
                    : undefined
                }
              />
            ))}
          </ul>
        )}
      </div>

      <MessageForm onSend={send} />
    </>
  )

  if (embedded) return <EmbeddedSection>{content}</EmbeddedSection>
  return (
    <section className="grid gap-5 rounded-card border bg-card p-6 text-card-foreground">
      <header className="grid gap-1 border-b pb-4">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h1 className="font-display text-2xl font-bold tracking-tight">{listing.title}</h1>
          <Link
            to={`/listings/${listingId}`}
            className="text-sm font-medium text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
          >
            Back to listing
          </Link>
        </div>
        <p className="text-sm text-muted-foreground">
          Message board · approved participants only · Automatically refreshed
        </p>
      </header>
      {content}
    </section>
  )
}

function RetryAlert({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <Alert className="flex flex-wrap items-center justify-between gap-3">
      <span>{message}</span>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          Try again
        </Button>
      )}
    </Alert>
  )
}

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => [...part][0]!.toUpperCase())
    .join('')
}

function formatTime(iso: string): string {
  return new Date(iso).toLocaleString('en-GB', {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'Europe/Istanbul',
  })
}

interface MessageItemProps {
  message: BoardMessage
  own: boolean
  byOrganizer: boolean
  /** Pano açıldıktan sonra geldi (yoklamayla ya da kendisi gönderdi). */
  arrived: boolean
  /** Verilmezse kullanıcının silme yetkisi yoktur. */
  onDelete?: (message: BoardMessage) => Promise<void>
}

function MessageItem({ message, own, byOrganizer, arrived, onDelete }: MessageItemProps) {
  const [deleting, setDeleting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const name = message.author?.displayName ?? 'Deleted user'

  async function handleDelete() {
    setDeleting(true)
    setError(null)
    try {
      await onDelete?.(message)
    } catch (caught) {
      setError(errorMessage(caught))
    }
    setDeleting(false)
  }

  return (
    <li
      className={cn(
        'grid grid-cols-[auto_1fr_auto] items-start gap-x-4 gap-y-2',
        arrived && 'animate-enter',
      )}
    >
      <span
        aria-hidden
        className="grid size-10 place-items-center rounded-full bg-muted text-xs font-bold text-secondary"
      >
        {initials(name)}
      </span>
      <div className="grid min-w-0 gap-1">
        <div className="flex flex-wrap items-baseline gap-x-2 text-sm">
          <span className="font-semibold">
            {message.author ? (
              <Link
                to={own ? '/profile' : `/users/${encodeURIComponent(message.author.id)}`}
                className="hover:underline focus-visible:underline"
              >
                {own ? 'You' : name}
              </Link>
            ) : (
              name
            )}
            {byOrganizer && ' · Organizer'}
          </span>
          <time dateTime={message.createdAt} className="text-xs text-muted-foreground">
            {formatTime(message.createdAt)}
          </time>
        </div>
        {message.body !== null && (
          <p className="rounded-xl bg-muted px-4 py-2.5 text-sm break-words whitespace-pre-wrap">
            {message.body}
          </p>
        )}
        {message.moderationStatus === 'under_review' && (
          <div className="text-xs text-muted-foreground">
            <span className="font-semibold text-primary">Under review</span>{' '}
            <span>Hidden from others until a moderator decides.</span>
          </div>
        )}
        {message.moderationStatus === 'removed' && (
          <div className="text-xs font-semibold text-primary">Removed by a moderator</div>
        )}
      </div>
      {(onDelete || (!own && message.body !== null)) && (
        <div className="flex items-center gap-2">
          {!own && message.body !== null && (
            <ReportDialog targetType="message" targetId={message.id} triggerLabel="Report" />
          )}
          {onDelete && (
            <Button
              variant="outline"
              size="sm"
              disabled={deleting}
              onClick={handleDelete}
              aria-label={own ? 'Delete your message' : `Delete message from ${name}`}
            >
              Delete
            </Button>
          )}
        </div>
      )}
      {error && <Alert className="col-span-full">{error}</Alert>}
    </li>
  )
}

function MessageForm({ onSend }: { onSend: (text: string) => Promise<void> }) {
  const [text, setText] = useState('')
  const [fieldError, setFieldError] = useState<string | undefined>()
  const [formError, setFormError] = useState<string | null>(null)
  const [sending, setSending] = useState(false)
  const id = useId()
  const errorId = `${id}-error`

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const invalid = validateMessage(text)
    setFieldError(invalid)
    setFormError(null)
    if (invalid) return

    setSending(true)
    try {
      await onSend(text.trim())
      setText('')
    } catch (error) {
      const fromServer = fieldErrorMap(toProblem(error)).body
      if (fromServer) setFieldError(fromServer)
      else setFormError(errorMessage(error))
    }
    setSending(false)
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="grid gap-2 border-t pt-5">
      {formError && <Alert>{formError}</Alert>}
      <label htmlFor={id} className="sr-only">
        Write a message
      </label>
      <div className="flex items-start gap-3">
        <Textarea
          id={id}
          rows={1}
          placeholder="Write a message…"
          value={text}
          // `disabled` olsaydı gönderince odak kaybolurdu.
          readOnly={sending}
          onChange={(event) => setText(event.target.value)}
          aria-invalid={fieldError ? true : undefined}
          aria-describedby={fieldError ? errorId : undefined}
        />
        <Button type="submit" disabled={sending}>
          {sending ? 'Sending…' : 'Send'}
        </Button>
      </div>
      {fieldError && (
        <p id={errorId} className="text-xs text-primary">
          {fieldError}
        </p>
      )}
    </form>
  )
}
