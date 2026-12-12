import 'leaflet/dist/leaflet.css'
import { useEffect } from 'react'
import { Circle, CircleMarker, MapContainer, TileLayer, useMap, useMapEvents } from 'react-leaflet'
import type { Point } from '@/components/LocationPicker'
import type { ListingSummary } from '@/lib/discover'

// Nokta seçilmemişse İstanbul (Sultanahmet) ortada; LocationPicker ile aynı.
const ISTANBUL: Point = { lat: 41.0082, lng: 28.9784 }
/** İlçe merkezinde çizilen gölgeli alanın yarıçapı (m). Backend ilçe sınırını vermez (US-12-S3). */
const AREA_RADIUS_M = 1500
// Tema renkleri; SVG öznitelikleri CSS değişkenini okumaz (LocationPicker ile aynı).
const PRIMARY = '#ff5a3c'
const SECONDARY = '#0e9f72'

interface DiscoverMapProps {
  listings: ListingSummary[]
  /** Mesafelerin ölçüldüğü nokta (konum ya da haritada seçilen). */
  point: Point | null
  onPick: (point: Point) => void
  onSelect: (listingId: string) => void
  selectedId: string | null
}

function ClickToPick({ onPick }: { onPick: (point: Point) => void }) {
  useMapEvents({
    click(event) {
      onPick({ lat: Number(event.latlng.lat.toFixed(5)), lng: Number(event.latlng.lng.toFixed(5)) })
    },
  })
  return null
}

/** Nokta değişince harita oraya ortalanır (US-17-S1). */
function FollowPoint({ point }: { point: Point | null }) {
  const map = useMap()
  useEffect(() => {
    if (point) map.setView([point.lat, point.lng], Math.max(map.getZoom(), 12))
  }, [map, point])
  return null
}

/**
 * Keşif haritası (US-17, FR-20): ilanlar ilçe merkezinde gölgeli bir alan olarak görünür; tam
 * buluşma noktası hiç kullanılmaz (US-12-S3, FR-13). Alana tıklamak ilanı seçer, boş yere
 * tıklamak mesafe noktasını seçer (US-17-S2).
 */
export default function DiscoverMap({ listings, point, onPick, onSelect, selectedId }: DiscoverMapProps) {
  const center = point ?? ISTANBUL
  return (
    <div role="group" aria-label="Activities map" className="h-[28rem] overflow-hidden rounded-xl border">
      <MapContainer center={[center.lat, center.lng]} zoom={point ? 12 : 11} className="h-full w-full" scrollWheelZoom>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <ClickToPick onPick={onPick} />
        <FollowPoint point={point} />
        {listings.map((listing) => {
          const selected = listing.id === selectedId
          return (
            <Circle
              key={listing.id}
              center={[listing.publicArea.center.lat, listing.publicArea.center.lng]}
              radius={AREA_RADIUS_M}
              // Alan tıklaması haritaya geçip mesafe noktasını değiştirmesin.
              bubblingMouseEvents={false}
              pathOptions={{
                color: SECONDARY,
                fillColor: SECONDARY,
                fillOpacity: selected ? 0.45 : 0.2,
                weight: selected ? 3 : 1,
              }}
              eventHandlers={{ click: () => onSelect(listing.id) }}
            />
          )
        })}
        {point && (
          <CircleMarker
            center={[point.lat, point.lng]}
            radius={7}
            pathOptions={{ color: PRIMARY, fillColor: PRIMARY, fillOpacity: 0.9 }}
          />
        )}
      </MapContainer>
    </div>
  )
}
