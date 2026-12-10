import type { ComponentProps } from 'react'
import { cn } from '@/lib/utils'

export function Textarea({ className, ...props }: ComponentProps<'textarea'>) {
  return (
    <textarea
      className={cn(
        'min-h-11 w-full resize-y rounded-xl border bg-card px-4 py-2.5 text-sm text-card-foreground outline-none transition-colors placeholder:text-muted-foreground focus-visible:ring-2 focus-visible:ring-ring aria-invalid:border-primary disabled:opacity-50',
        className,
      )}
      {...props}
    />
  )
}
