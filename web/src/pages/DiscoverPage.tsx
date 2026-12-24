import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import Filters from '@/components/discover/Filters'
import ListingCard from '@/components/discover/ListingCard'
import RecommendationsSection from '@/components/discover/RecommendationsSection'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { getCategories, type Category } from '@/lib/auth-api'
import {
  hasFilters,
  PAGE_SIZE,
  readFilters,
  searchListings,
  searchQuery,
  writeFilters,
  type DiscoverFilters,
  type ListingPage,
} from '@/lib/discover'
import { errorMessage, toProblem } from '@/lib/problem'
import { cn } from '@/lib/utils'

// Leaflet yalnızca harita görünümünde yüklenir (#105'teki LocationPicker gibi).
const DiscoverMap = lazy(() => import('@/components/discover/DiscoverMap'))

type Load =
  | { key: string; kind: 'ok'; page: ListingPage }
  | { key: string; kind: 'error'; message: string; fields: Record<string, string> }

type LocationState = 'idle' | 'locating' | 'denied'
type Point = { lat: number; lng: number }

/**
 * Keşif (US-16, US-17, US-35; FR-18 – FR-21): arama, filtreler, liste ve harita. Filtreler URL
 * sorgu parametrelerindedir; cihaz koordinatları yalnızca sayfa açıkken tutulur.
 */
export default function DiscoverPage() {
  const [params, setParams] = useSearchParams()
  const [devicePoint, setDevicePoint] = useState<Point | null>(null)
  const locationRequest = useRef(0)
  const urlFilters = readFilters(params)
  const filters = { ...urlFilters, ...devicePoint }
  // Blur + tıklama aynı event döngüsünde arka arkaya çağrılınca React Router'ın eski
  // `searchParams` değerini ezmesin diye son yazılan URL filtrelerini senkron ref'te tutuyoruz.
  const latestRef = useRef<DiscoverFilters>(urlFilters)
  useEffect(() => {
    latestRef.current = readFilters(params)
  }, [params])
  const dateRangeError =
    filters.from && filters.to && filters.from > filters.to
      ? 'End date must be on or after the start date.'
      : undefined
  const key = searchQuery(filters).toString()
  const [categories, setCategories] = useState<Category[]>([])
  const [load, setLoad] = useState<Load | null>(null)
  const [location, setLocation] = useState<LocationState>('idle')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  // null: kullanıcı henüz açıp kapatmadı; panel yalnızca içindeki bir alanda hata varsa açılır.
  const [filtersOpen, setFiltersOpen] = useState<boolean | null>(null)
  const hasPoint = filters.lat !== null && filters.lng !== null

  useEffect(() => {
    let active = true
    getCategories()
      .then((items) => active && setCategories(items))
      .catch(() => undefined) // kategoriler yüklenemezse yalnızca o filtre boş kalır
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (dateRangeError) return
    const controller = new AbortController()
    searchListings({ ...readFilters(params), ...devicePoint }, controller.signal)
      .then((page): Load => ({ key, kind: 'ok', page }))
      .catch((error: unknown): Load | null => {
        if (controller.signal.aborted) return null
        const problem = toProblem(error)
        const fields: Record<string, string> = {}
        for (const item of problem?.errors ?? []) {
          const field = item.field.split('.')[0]!
          fields[field] ??= item.message
        }
        return { key, kind: 'error', message: errorMessage(error), fields }
      })
      .then((next) => next && !controller.signal.aborted && setLoad(next))
    return () => controller.abort()
  }, [dateRangeError, devicePoint, key, params])

  /** Filtreleri URL'ye yazar; `keepPage` yoksa sayfa 1'e döner. */
  function update(patch: Partial<DiscoverFilters>, keepPage = false) {
    const current = latestRef.current
    const next: DiscoverFilters = {
      ...current,
      ...patch,
      page: keepPage ? (patch.page ?? current.page) : 1,
    }
    latestRef.current = next
    setParams(writeFilters(next))
  }

  function toggleCategory(id: string) {
    const current = latestRef.current.categories
    const categories = current.includes(id)
      ? current.filter((item) => item !== id)
      : [...current, id]
    update({ categories })
  }

  function locate() {
    const request = ++locationRequest.current
    const fail = () => {
      if (request !== locationRequest.current) return
      setLocation('denied')
    }
    if (!('geolocation' in navigator)) {
      fail()
      return
    }
    setLocation('locating')
    navigator.geolocation.getCurrentPosition(
      (position) => {
        if (request !== locationRequest.current) return
        setLocation('idle')
        setDevicePoint({
          lat: Number(position.coords.latitude.toFixed(5)),
          lng: Number(position.coords.longitude.toFixed(5)),
        })
      },
      fail,
      { timeout: 10_000, maximumAge: 60_000 },
    )
  }

  /** "Use my location" düğmeleri (sayfadaki ve filtre panelindeki): sayfa 1'e döner. */
  function requestLocation() {
    if (filters.page > 1) update({})
    locate()
  }

  function showMap() {
    // US-17-S1: haritayı açınca konum istenir; izin yoksa nokta seçtirilir (US-17-S2).
    update({ view: 'map' })
    if (!hasPoint && location !== 'locating') locate()
  }

  function pickPoint(point: Point) {
    locationRequest.current += 1
    setDevicePoint(null)
    setLocation('idle')
    update(point)
  }

  function clearFilters() {
    const { view, lat, lng } = latestRef.current
    const next = { ...readFilters(new URLSearchParams()), view, lat, lng }
    latestRef.current = next
    setParams(writeFilters(next))
  }

  const current = dateRangeError ? null : load?.key === key ? load : null
  const page = current?.kind === 'ok' ? current.page : null
  const fieldErrors: Record<string, string> = {
    ...(current?.kind === 'error' ? current.fields : {}),
    ...(dateRangeError && { to: dateRangeError }),
  }
  const pages = page ? Math.max(1, Math.ceil(page.totalItems / PAGE_SIZE.list)) : 1
  const selected = page?.items.find((item) => item.id === selectedId) ?? null
  const panelOpen = filtersOpen ?? Object.keys(fieldErrors).some((field) => field !== 'q')

  return (
    <section className="grid gap-6 py-10">
      <div className="grid gap-1">
        <h1 className="font-display text-4xl font-bold tracking-tight">Find your next activity</h1>
        <p className="text-muted-foreground">
          Browse upcoming activities or explore public areas on the map.
        </p>
      </div>

      <Filters
        filters={filters}
        categories={categories}
        onChange={update}
        onToggleCategory={toggleCategory}
        errors={fieldErrors}
        open={panelOpen}
        onToggle={() => setFiltersOpen(!panelOpen)}
        onLocate={requestLocation}
        locating={location === 'locating'}
      />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="group" aria-label="View" className="flex gap-1 rounded-xl border p-1">
          {(['list', 'map'] as const).map((view) => (
            <button
              key={view}
              type="button"
              aria-pressed={filters.view === view}
              onClick={() => (view === 'map' ? showMap() : update({ view: 'list' }))}
              className={cn(
                'rounded-lg px-4 py-1.5 text-sm font-semibold',
                filters.view === view ? 'bg-primary/10 text-primary' : 'text-muted-foreground hover:bg-muted',
              )}
            >
              {view === 'list' ? 'List' : 'Map'}
            </button>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-3 text-sm">
          {hasPoint && (
            <span className="text-muted-foreground">
              Centre: {filters.lat!.toFixed(3)}, {filters.lng!.toFixed(3)}
            </span>
          )}
          <Button variant="outline" size="sm" disabled={location === 'locating'} onClick={requestLocation}>
            {location === 'locating' ? 'Locating…' : 'Use my location'}
          </Button>
        </div>
      </div>

      {location === 'denied' && (
        <p role="status" className="rounded-xl border border-primary/50 bg-primary/10 px-4 py-3 text-sm">
          Location not allowed. Click on the map to choose a point; activities around it are shown and
          the distance filter becomes available.
        </p>
      )}

      {filters.view === 'list' && !hasFilters(filters) && filters.page === 1 && <RecommendationsSection />}

      {dateRangeError && <Alert>{dateRangeError}</Alert>}
      {!dateRangeError && !current && <p className="text-sm text-muted-foreground">Loading activities…</p>}
      {current?.kind === 'error' && <Alert>{current.message}</Alert>}

      {page && page.items.length === 0 && (
        <div className="grid justify-items-start gap-3 rounded-card border border-dashed p-6">
          <p className="font-semibold">No activities found</p>
          <p className="text-sm text-muted-foreground">Try other filters or a wider distance.</p>
          {hasFilters(filters) && (
            <Button variant="outline" size="sm" onClick={clearFilters}>
              Clear filters
            </Button>
          )}
        </div>
      )}

      {filters.view === 'list' && page && page.items.length > 0 && (
        <>
          <p className="text-sm text-muted-foreground">
            {page.totalItems} {page.totalItems === 1 ? 'activity' : 'activities'} · sorted by start time
          </p>
          <ul aria-label="Activities" className="grid gap-3 md:grid-cols-2">
            {page.items.map((listing) => (
              <li key={listing.id}>
                <ListingCard listing={listing} />
              </li>
            ))}
          </ul>
          {pages > 1 && (
            <nav aria-label="Pagination" className="flex items-center gap-3 text-sm">
              <Button
                variant="outline"
                size="sm"
                disabled={filters.page <= 1}
                onClick={() => {
                  update({ page: filters.page - 1 }, true)
                  try {
                    window.scrollTo(0, 0)
                  } catch {
                    // jsdom does not implement window.scrollTo
                  }
                }}
              >
                Previous
              </Button>
              <span className="text-muted-foreground">
                Page {filters.page} of {pages}
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={filters.page >= pages}
                onClick={() => {
                  update({ page: filters.page + 1 }, true)
                  try {
                    window.scrollTo(0, 0)
                  } catch {
                    // jsdom does not implement window.scrollTo
                  }
                }}
              >
                Next
              </Button>
            </nav>
          )}
        </>
      )}

      {filters.view === 'map' && (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
          <div className="grid gap-2">
            {!hasPoint && (
              <p className="text-sm font-semibold">Choose a point on the map to see activities around it.</p>
            )}
            <Suspense fallback={<div className="h-[28rem] rounded-xl border bg-muted" aria-label="Loading map" />}>
              <DiscoverMap
                listings={page?.items ?? []}
                point={hasPoint ? { lat: filters.lat!, lng: filters.lng! } : null}
                onPick={pickPoint}
                onSelect={setSelectedId}
                selectedId={selectedId}
              />
            </Suspense>
            <p className="text-xs text-muted-foreground">
              Public areas only: each activity is shown around its district centre, never at the
              meeting point. Distance is measured from the district centre.
              {page && page.totalItems > PAGE_SIZE.map && ` Showing the first ${PAGE_SIZE.map} activities.`}
            </p>
          </div>
          <aside aria-label="Selected activity" className="grid content-start gap-2">
            {selected ? (
              <>
                <ListingCard listing={selected} compact />
                <Button asChild size="sm" className="justify-self-start">
                  <Link to={`/listings/${selected.id}`}>View details</Link>
                </Button>
              </>
            ) : (
              <p className="text-sm text-muted-foreground">Select an area on the map to see the activity.</p>
            )}
          </aside>
        </div>
      )}
    </section>
  )
}
