import { useId, type ComponentProps, type ReactNode } from 'react'
import { Input } from '@/components/ui/input'
import { cn } from '@/lib/utils'

interface TextFieldProps extends Omit<ComponentProps<'input'>, 'id'> {
  label: string
  error?: string
  hint?: string
  /** Alanın sağ ucunda duran öğe (ör. şifreyi göster/gizle düğmesi). */
  adornment?: ReactNode
  /** Etiket alanın içinde durur, odaklanınca ya da alan doluyken yukarı küçülür (giriş sayfası). */
  floating?: boolean
}

/** Etiketli giriş alanı: hata ve ipucu metinleri `aria-describedby` ile alana bağlanır. */
export default function TextField({ label, error, hint, adornment, floating = false, ...inputProps }: TextFieldProps) {
  const id = useId()
  const hintId = `${id}-hint`
  const errorId = `${id}-error`
  const describedBy = [hint ? hintId : null, error ? errorId : null].filter(Boolean).join(' ')

  return (
    <div className="grid gap-1.5">
      {!floating && (
        <label htmlFor={id} className="text-sm font-medium">
          {label}
        </label>
      )}
      <div className="relative">
        <Input
          id={id}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy || undefined}
          {...inputProps}
          // Kayan etiket, boş alanı `:placeholder-shown` ile anlar; bu yüzden yer tutucu tek boşluktur.
          placeholder={floating ? ' ' : inputProps.placeholder}
          className={cn(
            floating && 'peer h-14 rounded-2xl px-4 pt-5 pb-1.5 text-base',
            adornment && 'pr-12',
            inputProps.className,
          )}
        />
        {floating && (
          <label
            htmlFor={id}
            className="pointer-events-none absolute top-1/2 left-4 -translate-y-1/2 text-base text-muted-foreground transition-all duration-150 peer-focus:top-3.5 peer-focus:text-xs peer-autofill:top-3.5 peer-autofill:text-xs peer-[:not(:placeholder-shown)]:top-3.5 peer-[:not(:placeholder-shown)]:text-xs"
          >
            {label}
          </label>
        )}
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
