import { useId, type ComponentProps, type ReactNode } from 'react'
import { Input } from '@/components/ui/input'

interface TextFieldProps extends Omit<ComponentProps<'input'>, 'id'> {
  label: string
  error?: string
  hint?: string
  /** Alanın sağ ucunda duran öğe (ör. şifreyi göster/gizle düğmesi). */
  adornment?: ReactNode
}

/** Etiketli giriş alanı: hata ve ipucu metinleri `aria-describedby` ile alana bağlanır. */
export default function TextField({ label, error, hint, adornment, ...inputProps }: TextFieldProps) {
  const id = useId()
  const hintId = `${id}-hint`
  const errorId = `${id}-error`
  const describedBy = [hint ? hintId : null, error ? errorId : null].filter(Boolean).join(' ')

  return (
    <div className="grid gap-1.5">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      <div className="relative">
        <Input
          id={id}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy || undefined}
          className={adornment ? 'pr-12' : undefined}
          {...inputProps}
        />
        {adornment && <div className="absolute inset-y-0 right-1 flex items-center">{adornment}</div>}
      </div>
      {hint && (
        <p id={hintId} className="text-xs text-muted-foreground">
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} className="text-xs text-primary">
          {error}
        </p>
      )}
    </div>
  )
}
