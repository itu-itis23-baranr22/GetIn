import { useId, type ComponentProps, type ReactNode } from 'react'

interface CheckboxFieldProps extends Omit<ComponentProps<'input'>, 'id' | 'type' | 'children'> {
  children: ReactNode
  error?: string
}

export default function CheckboxField({ children, error, ...inputProps }: CheckboxFieldProps) {
  const id = useId()
  const errorId = `${id}-error`

  return (
    <div className="grid gap-1.5">
      <div className="flex items-start gap-3">
        <input
          id={id}
          type="checkbox"
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          className="mt-0.5 size-4 shrink-0 accent-primary"
          {...inputProps}
        />
        <label htmlFor={id} className="text-sm">
          {children}
        </label>
      </div>
      {error && (
        <p id={errorId} className="text-xs text-primary">
          {error}
        </p>
      )}
    </div>
  )
}
