import type { ComponentProps, ReactNode } from 'react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

/** Input ile aynı görünümde native select (shadcn Select paketi yok). */
export function Select({ className, ...props }: ComponentProps<'select'>) {
  return (
    <select
      className={cn(
        'h-11 w-full rounded-xl border bg-card px-3 text-sm text-card-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring aria-invalid:border-primary disabled:opacity-50',
        className,
      )}
      {...props}
    />
  )
}

/** Backend'de henüz olmayan bir şeyi moderatöre söyleyen kısa not. */
export function BackendNote({ children }: { children: ReactNode }) {
  return (
    <p className="rounded-xl border border-dashed px-3 py-2 text-xs text-muted-foreground">
      <span className="font-semibold text-foreground">Note: </span>
      {children}
    </p>
  )
}

export function Badge({ children, tone = 'muted' }: { children: ReactNode; tone?: 'muted' | 'warn' }) {
  return (
    <span
      className={cn(
        'rounded-full px-3 py-0.5 text-xs font-semibold',
        tone === 'warn' ? 'bg-primary/10 text-primary' : 'bg-muted text-muted-foreground',
      )}
    >
      {children}
    </span>
  )
}

interface PagerProps {
  page: number
  pageSize: number
  totalItems: number
  onPage: (page: number) => void
}

export function Pager({ page, pageSize, totalItems, onPage }: PagerProps) {
  const pages = Math.max(1, Math.ceil(totalItems / pageSize))
  if (pages <= 1) return null
  return (
    <nav aria-label="Pagination" className="flex items-center justify-between gap-2 text-sm">
      <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => onPage(page - 1)}>
        Previous
      </Button>
      <span className="text-muted-foreground">
        Page {page} of {pages}
      </span>
      <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => onPage(page + 1)}>
        Next
      </Button>
    </nav>
  )
}
