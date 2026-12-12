import 'leaflet/dist/leaflet.css'
import { useEffect } from 'react'
import { CircleMarker, MapContainer, TileLayer, useMap, useMapEvents } from 'react-leaflet'

export interface Point {
  lat: number
  lng: number
}

// Harita açıldığında İstanbul (Sultanahmet) ortada.
const ISTANBUL: Point = { lat: 41.0082, lng: 28.9784 }

interface LocationPickerProps {
  value: Point | null
  onChange: (point: Point) => void
  /** Haritanın erişilebilir adı. */
  label?: string
  invalid?: boolean
}

function ClickToPick({ onChange }: { onChange: (point: Point) => void }) {
  useMapEvents({
    click(event) {
      onChange({
        lat: Number(event.latlng.lat.toFixed(6)),
        lng: Number(event.latlng.lng.toFixed(6)),
      })
    },
  })
  return null
}

/** Seçilen nokta değişince (ör. düzenleme formu yüklenince) haritayı oraya taşır. */
function FollowPoint({ point }: { point: Point | null }) {
  const map = useMap()
  useEffect(() => {
    if (point) map.setView([point.lat, point.lng], Math.max(map.getZoom(), 14))
  }, [map, point])
  return null
}

/**
 * Leaflet ile buluşma noktası seçimi (FR-10, #30): haritaya tıklanan nokta seçilir. Tam nokta
 * yalnızca organizatöre ve onaylı katılımcılara gösterilir; diğerleri ilçeyi görür (FR-13).
 */
export default function LocationPicker({
  value,
  onChange,
  label = 'Meeting point map',
  invalid,
}: LocationPickerProps) {
  const center = value ?? ISTANBUL
  return (
    <div
      role="group"
      aria-label={label}
      className={`h-72 overflow-hidden rounded-xl border ${invalid ? 'border-primary' : ''}`}
    >
      <MapContainer
        center={[center.lat, center.lng]}
        zoom={value ? 14 : 11}
        className="h-full w-full"
        scrollWheelZoom
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <ClickToPick onChange={onChange} />
        <FollowPoint point={value} />
        {/* Tema rengi (--primary); SVG özniteliği CSS değişkenini okumaz. */}
        {value && (
          <CircleMarker
            center={[value.lat, value.lng]}
            radius={10}
            pathOptions={{ color: '#ff5a3c', fillColor: '#ff5a3c', fillOpacity: 0.6 }}
          />
        )}
      </MapContainer>
    </div>
  )
}
