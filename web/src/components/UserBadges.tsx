import { CalendarX2, GraduationCap, type LucideIcon } from 'lucide-react'
import { cn } from '@/lib/utils'

type BadgeProps = {
  icon: LucideIcon
  tone: 'ok' | 'warn'
  label: string
  /** Yalnızca simge görünür; metin ekran okuyucuya ve fareyle üzerine gelince ipucuna kalır. */
  iconOnly?: boolean
}

/** Dolu daire içinde simge ve yanında metin. Simge süstür; anlamı ekran okuyucuya metin verir. */
function Badge({ icon: Icon, tone, label, iconOnly = false }: BadgeProps) {
  const symbol = (
    <span
      aria-hidden
      className={cn(
        'grid size-5 shrink-0 place-items-center rounded-full',
        tone === 'ok' ? 'bg-secondary text-secondary-foreground' : 'bg-primary text-primary-foreground',
      )}
    >
      <Icon className="size-3.5" />
    </span>
  )
  if (iconOnly) {
    return (
      <span title={label} className="relative inline-flex">
        {symbol}
        <span className="sr-only">{label}</span>
      </span>
    )
  }
  return (
    <span
      className={cn(
        'inline-flex w-fit max-w-full items-center gap-1.5 rounded-xl py-0.5 pr-2.5 pl-0.5 text-xs font-semibold',
        tone === 'ok' ? 'bg-secondary/10 text-secondary' : 'bg-primary/10 text-primary',
      )}
    >
      {symbol}
      <span>{label}</span>
    </span>
  )
}

/** Okul e-postasını doğrulamış kullanıcı; üniversite adıyla (FR-08). */
export function StudentBadge({
  student,
  iconOnly,
}: {
  student: { universityName: string } | null
  iconOnly?: boolean
}) {
  if (!student) return null
  return (
    <Badge
      icon={GraduationCap}
      tone="ok"
      label={`Verified student · ${student.universityName}`}
      iconOnly={iconOnly}
    />
  )
}

/** Son 90 günde sık iptal eden veya gelmeyen kullanıcı için uyarı (FR-54.1, US-42). */
export function OftenCancelsBadge({
  trust,
  iconOnly,
}: {
  trust: { oftenCancels: boolean }
  iconOnly?: boolean
}) {
  if (!trust.oftenCancels) return null
  return <Badge icon={CalendarX2} tone="warn" label="Often cancels" iconOnly={iconOnly} />
}
