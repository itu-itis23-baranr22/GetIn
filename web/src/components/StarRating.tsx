import { useId } from 'react'

const STARS = [1, 2, 3, 4, 5]

/** 1–5 yıldız seçimi; klavyeyle ok tuşlarıyla da seçilir (yerel radio grubu). */
export default function StarRating({
  label,
  value,
  onChange,
  disabled,
}: {
  label: string
  value: number | null
  onChange: (stars: number) => void
  disabled?: boolean
}) {
  const name = useId()
  return (
    <fieldset className="flex gap-1" disabled={disabled}>
      <legend className="sr-only">{label}</legend>
      {STARS.map((stars) => (
        <label key={stars} className="cursor-pointer has-disabled:cursor-default">
          <input
            type="radio"
            name={name}
            value={stars}
            checked={value === stars}
            onChange={() => onChange(stars)}
            aria-label={`${stars} ${stars === 1 ? 'star' : 'stars'}`}
            className="peer sr-only"
          />
          <span
            aria-hidden
            className={`block rounded px-0.5 text-2xl leading-none peer-focus-visible:ring-2 peer-focus-visible:ring-ring ${
              value !== null && stars <= value ? 'text-primary' : 'text-muted-foreground/40'
            }`}
          >
            ★
          </span>
        </label>
      ))}
    </fieldset>
  )
}
