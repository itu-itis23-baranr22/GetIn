import { useEffect, useId, useRef, useState, type FormEvent } from 'react'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import {
  COMMENT_MAX,
  createReport,
  REPORT_REASONS,
  type ReportReason,
  type ReportTarget,
} from '@/lib/moderation-api'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'

const TARGET_LABEL: Record<ReportTarget, string> = {
  listing: 'listing',
  message: 'message',
  user: 'user',
}

interface ReportDialogProps {
  targetType: ReportTarget
  targetId: string
  /** Açma düğmesinin metni; varsayılan "Report user" / "Report listing" / "Report message". */
  triggerLabel?: string
}

type Outcome = 'sent' | 'duplicate' | null

/**
 * İlan, mesaj veya kullanıcı şikayeti (US-29, FR-47). Native <dialog>: odak diyaloğun içinde
 * kalır, Esc kapatır. Aynı hedefi ikinci kez şikayet etmek 409 ALREADY_EXISTS döner (US-29-S2).
 */
export default function ReportDialog({ targetType, targetId, triggerLabel }: ReportDialogProps) {
  const id = useId()
  const dialogRef = useRef<HTMLDialogElement>(null)
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState<ReportReason | null>(null)
  const [comment, setComment] = useState('')
  const [reasonError, setReasonError] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [outcome, setOutcome] = useState<Outcome>(null)
  // Her açılışta artar (#107'deki AuthProvider `versionRef` yaklaşımı): diyalog kapatılıp yeniden
  // açıldıysa, önceki açılışta gönderilen isteğin geç gelen yanıtı yeni formu değiştirmesin.
  const versionRef = useRef(0)
  const noun = TARGET_LABEL[targetType]

  useEffect(() => {
    const dialog = dialogRef.current
    if (open && dialog && !dialog.open) dialog.showModal()
  }, [open])

  function show() {
    versionRef.current += 1
    setBusy(false) // önceki açılışın isteği sürüyorsa yeni form kilitli kalmasın
    setReason(null)
    setComment('')
    setReasonError(null)
    setError(null)
    setOutcome(null)
    setOpen(true)
  }

  function close() {
    dialogRef.current?.close()
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!reason) {
      setReasonError('Choose a reason.')
      return
    }
    setBusy(true)
    setError(null)
    const startedAt = versionRef.current
    // Yanıt geldiğinde diyalog bu arada yeniden açıldıysa yanıt eskidir.
    const isCurrent = () => versionRef.current === startedAt
    try {
      await createReport({ targetType, targetId, reason, comment: comment.trim() || null })
      if (isCurrent()) setOutcome('sent')
    } catch (caught) {
      if (!isCurrent()) return
      const problem = toProblem(caught)
      if (problem?.status === 409 && problem.code === 'ALREADY_EXISTS') setOutcome('duplicate')
      else setError(Object.values(fieldErrorMap(problem))[0] ?? errorMessage(caught))
    }
    if (isCurrent()) setBusy(false)
  }

  return (
    <>
      <Button variant="outline" size="sm" onClick={show}>
        {triggerLabel ?? `Report ${noun}`}
      </Button>
      {open && (
        <dialog
          ref={dialogRef}
          aria-labelledby={`${id}-title`}
          onClose={() => setOpen(false)}
          className="m-auto w-[min(32rem,calc(100%-2rem))] animate-modal rounded-card border bg-card p-6 text-card-foreground backdrop:animate-fade backdrop:bg-black/40"
        >
          <h2 id={`${id}-title`} className="font-display text-2xl font-bold">
            Report this {noun}
          </h2>
          {outcome ? (
            <div className="mt-4 grid gap-4">
              <p role="status" className="text-sm">
                {outcome === 'sent'
                  ? 'Thank you. Moderators will review your report.'
                  : 'You have already reported this. Your report has already been received.'}
              </p>
              <Button className="justify-self-end" onClick={close}>
                Close
              </Button>
            </div>
          ) : (
            <form noValidate onSubmit={handleSubmit} className="mt-4 grid gap-4">
              <fieldset className="grid gap-2" aria-describedby={reasonError ? `${id}-reason-error` : undefined}>
                <legend className="mb-1 text-sm font-semibold">Reason</legend>
                {REPORT_REASONS.map((item) => (
                  <label key={item.value} className="flex items-center gap-2 text-sm">
                    <input
                      type="radio"
                      name={`${id}-reason`}
                      value={item.value}
                      checked={reason === item.value}
                      onChange={() => {
                        setReason(item.value)
                        setReasonError(null)
                      }}
                    />
                    {item.label}
                  </label>
                ))}
                {reasonError && (
                  <span id={`${id}-reason-error`} className="text-xs font-semibold text-primary">
                    {reasonError}
                  </span>
                )}
              </fieldset>
              <label className="grid gap-1.5 text-sm font-semibold">
                Details (optional)
                <Textarea
                  value={comment}
                  rows={3}
                  maxLength={COMMENT_MAX}
                  onChange={(event) => setComment(event.target.value)}
                />
                <span className="text-xs font-normal text-muted-foreground">
                  {comment.trim().length}/{COMMENT_MAX} characters
                </span>
              </label>
              {error && <Alert>{error}</Alert>}
              <div className="flex justify-end gap-2">
                <Button type="button" variant="ghost" onClick={close}>
                  Cancel
                </Button>
                <Button type="submit" disabled={busy}>
                  Send report
                </Button>
              </div>
            </form>
          )}
        </dialog>
      )}
    </>
  )
}
