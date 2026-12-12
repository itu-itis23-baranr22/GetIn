import { useState, type FormEvent } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { Category } from '@/lib/auth-api'
import { DIFFICULTIES, DISTANCES_KM, type DiscoverFilters } from '@/lib/discover'
import type { Difficulty } from '@/lib/listings-api'

const SELECT =
  'h-11 w-full rounded-xl border bg-card px-3 text-sm text-card-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50 aria-invalid:border-primary'

interface FiltersProps {
  filters: DiscoverFilters
  categories: Category[]
  /** Filtre değişti; sayfa 1'e döner. */
  onChange: (patch: Partial<DiscoverFilters>) => void
  /** Alan adına göre sunucu hataları (422): `q`, `from`, `to`, `maxCost`, `radiusKm`… */
  errors: Record<string, string>
}

function FieldError({ message }: { message?: string }) {
  return message ? <span className="text-xs font-semibold text-primary">{message}</span> : null
}

/**
 * Keşif filtreleri (US-16, US-35; FR-19, FR-21). Seçimler hemen uygulanır; arama metni ve en
 * yüksek ücret "Search" ile. Mesafe, bir nokta seçilene kadar kapalıdır (US-17-S2).
 */
export default function Filters({ filters, categories, onChange, errors }: FiltersProps) {
  // Yazılan metin URL'den gelen değerle başlar; sayfa URL'si değişince bileşen yeniden kurulur.
  const [q, setQ] = useState(filters.q)
  const [maxCost, setMaxCost] = useState(filters.maxCost)
  const hasPoint = filters.lat !== null && filters.lng !== null

  function submit(event: FormEvent) {
    event.preventDefault()
    onChange({ q, maxCost })
  }

  function toggleCategory(id: string) {
    const next = filters.categories.includes(id)
      ? filters.categories.filter((item) => item !== id)
      : [...filters.categories, id]
    onChange({ categories: next })
  }

  return (
    <form role="search" aria-label="Filter activities" noValidate onSubmit={submit} className="grid gap-4">
      <div className="flex flex-wrap items-end gap-3">
        <label className="grid min-w-64 flex-1 gap-1.5 text-sm font-semibold">
          Search
          <Input
            type="search"
            placeholder="Hiking, laser tag, chess…"
            value={q}
            maxLength={100}
            aria-invalid={Boolean(errors.q)}
            onChange={(event) => setQ(event.target.value)}
          />
          <FieldError message={errors.q} />
        </label>
        <Button type="submit">Search</Button>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <div className="grid content-start gap-1.5">
          <label htmlFor="filter-from" className="text-sm font-semibold">
            From
          </label>
          <Input
            id="filter-from"
            type="date"
            value={filters.from}
            aria-invalid={Boolean(errors.from)}
            onChange={(event) => onChange({ from: event.target.value })}
          />
          <FieldError message={errors.from} />
          <label htmlFor="filter-to" className="text-sm font-semibold">
            To
          </label>
          <Input
            id="filter-to"
            type="date"
            value={filters.to}
            min={filters.from || undefined}
            aria-invalid={Boolean(errors.to)}
            onChange={(event) => onChange({ to: event.target.value })}
          />
          <FieldError message={errors.to} />
        </div>

        <div className="grid content-start gap-1.5">
          <label htmlFor="filter-difficulty" className="text-sm font-semibold">
            Difficulty
          </label>
          <select
            id="filter-difficulty"
            className={SELECT}
            value={filters.difficulty}
            onChange={(event) => onChange({ difficulty: event.target.value as Difficulty | '' })}
          >
            <option value="">All</option>
            {DIFFICULTIES.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
          <label htmlFor="filter-distance" className="text-sm font-semibold">
            Distance
          </label>
          <select
            id="filter-distance"
            className={SELECT}
            disabled={!hasPoint}
            aria-describedby="filter-distance-help"
            aria-invalid={Boolean(errors.radiusKm)}
            value={filters.radiusKm ?? ''}
            onChange={(event) => onChange({ radiusKm: event.target.value ? Number(event.target.value) : null })}
          >
            <option value="">Any distance</option>
            {DISTANCES_KM.map((km) => (
              <option key={km} value={km}>
                Within {km} km
              </option>
            ))}
          </select>
          <span id="filter-distance-help" className="text-xs text-muted-foreground">
            {hasPoint
              ? 'Measured from the centre of each district.'
              : 'Choose your location first (Use my location or click on the map).'}
          </span>
          <FieldError message={errors.radiusKm} />
        </div>

        <div className="grid content-start gap-1.5">
          <span className="text-sm font-semibold">Cost</span>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={filters.freeOnly}
              onChange={(event) => onChange({ freeOnly: event.target.checked })}
            />
            Free only
          </label>
          <label htmlFor="filter-max-cost" className="text-sm font-semibold">
            Max cost (₺)
          </label>
          <Input
            id="filter-max-cost"
            type="number"
            min={0}
            inputMode="decimal"
            value={maxCost}
            disabled={filters.freeOnly}
            aria-invalid={Boolean(errors.maxCost)}
            onChange={(event) => setMaxCost(event.target.value)}
            onBlur={() => maxCost !== filters.maxCost && onChange({ q, maxCost })}
          />
          <FieldError message={errors.maxCost} />
        </div>

        <fieldset className="grid content-start gap-1.5">
          <legend className="mb-1.5 text-sm font-semibold">Category</legend>
          {categories.map((category) => (
            <label key={category.id} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={filters.categories.includes(category.id)}
                onChange={() => toggleCategory(category.id)}
              />
              {category.name}
            </label>
          ))}
          <FieldError message={errors.category} />
        </fieldset>
      </div>
    </form>
  )
}
