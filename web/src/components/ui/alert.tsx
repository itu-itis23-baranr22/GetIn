import type { ComponentProps } from 'react'
import { cn } from '@/lib/utils'

/** Form düzeyindeki hata mesajı; ekran okuyuculara hemen duyurulur. */
export function Alert({ className, ...props }: ComponentProps<'div'>) {
  return (
    <div
      role="alert"
      className={cn(
        'animate-enter rounded-xl border border-primary/50 bg-primary/10 px-4 py-3 text-sm',
        className,
      )}
      {...props}
    />
  )
}
