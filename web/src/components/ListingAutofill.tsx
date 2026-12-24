import { useEffect, useId, useRef, useState, type FormEvent } from 'react'
import { LoaderCircle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import {
  parseDescription,
  PARSE_TEXT_MAX,
  PARSE_TEXT_MIN,
  type ListingDraft,
} from '@/lib/listings-api'
import { toProblem } from '@/lib/problem'

const LENGTH_MESSAGE = `Describe your activity in ${PARSE_TEXT_MIN}–${PARSE_TEXT_MAX} characters.`

/** Doldurma hatasının kullanıcıya gösterilecek hâli; hiçbiri formu kilitlemez (US-27-S4). */
function autofillError(error: unknown): string {
  const problem = toProblem(error)
  if (problem?.status === 422) return LENGTH_MESSAGE
  if (problem?.status === 429) return 'Daily limit reached. Fill the form manually.'
  // 503, ağ hatası ve beklenmeyen diğer hatalar: form elle doldurulur.
  return 'AI is unavailable right now. Fill the form manually.'
}

interface ListingAutofillProps {
  /** Başarılı yanıtla çağrılır; formu doldurmak (ve gerekirse onay istemek) sayfanın işi. */
  onDraft: (draft: ListingDraft) => void
  /** Her yeni doldurma denemesinde çağrılır: önceki taslağın bekleyen onayı geçersiz olur. */
  onStart?: () => void
}

/**
 * "Describe your activity" kutusu (US-27, FR-41): bir-iki cümlelik açıklamadan form taslağı ister.
 * Hiçbir şey kaydedilmez ya da yayımlanmaz (FR-42); kullanıcı formu kontrol edip kendisi yayımlar.
 */
export default function ListingAutofill({ onDraft, onStart }: ListingAutofillProps) {
  const id = useId()
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  // Sayfadan çıkıldıktan sonra gelen yanıt yok sayılır.
  const mounted = useRef(true)
  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
    }
  }, [])

  const length = text.trim().length

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (busy) return
    onStart?.()
    if (length < PARSE_TEXT_MIN || length > PARSE_TEXT_MAX) {
      setError(LENGTH_MESSAGE)
      return
    }
    setBusy(true)
    setError(null)
    try {
      const draft = await parseDescription(text.trim())
      if (mounted.current) onDraft(draft)
    } catch (caught) {
      if (mounted.current) setError(autofillError(caught))
    } finally {
      if (mounted.current) setBusy(false)
    }
  }

  const textId = `${id}-text`
  const describedBy = [`${id}-hint`, `${id}-count`, error ? `${id}-error` : null]
    .filter(Boolean)
    .join(' ')

  return (
    <form
      onSubmit={handleSubmit}
      noValidate
      aria-busy={busy || undefined}
      className="grid gap-3 rounded-2xl border bg-card p-5 text-card-foreground"
    >
      <label htmlFor={textId} className="font-display text-xl font-semibold">
        Describe your activity
      </label>
      <p id={`${id}-hint`} className="text-sm text-muted-foreground">
        Write a sentence or two and we fill in the form for you. Nothing is published until you
        check the form and press Publish.
      </p>
      <Textarea
        id={textId}
        rows={3}
        value={text}
        placeholder="e.g. Saturday 9am hike in Belgrad Forest, 6 people, free"
        aria-invalid={error === LENGTH_MESSAGE ? true : undefined}
        aria-describedby={describedBy}
        onChange={(event) => setText(event.target.value)}
      />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p
          id={`${id}-count`}
          className={
            length > PARSE_TEXT_MAX ? 'text-xs text-primary' : 'text-xs text-muted-foreground'
          }
        >
          {length} / {PARSE_TEXT_MAX} characters
        </p>
        <Button type="submit" disabled={busy}>
          {busy && <LoaderCircle aria-hidden className="motion-safe:animate-spin" />}
          {busy ? 'Filling the form…' : 'Fill the form'}
        </Button>
      </div>
      {error && (
        <p id={`${id}-error`} role="alert" className="text-sm text-primary">
          {error}
        </p>
      )}
    </form>
  )
}
