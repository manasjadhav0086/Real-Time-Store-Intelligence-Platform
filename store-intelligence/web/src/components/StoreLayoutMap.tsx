import { useEffect, useState } from 'react'
import { fetchProviderZones, layoutImageUrl, type ProviderZone } from '../lib/api'

type StoreLayoutMapProps = {
  zoneVisits: Record<string, number>
}

export function StoreLayoutMap({ zoneVisits }: StoreLayoutMapProps) {
  const [zones, setZones] = useState<ProviderZone[]>([])

  useEffect(() => {
    fetchProviderZones().then(setZones).catch(console.error)
  }, [])

  const max = Math.max(...Object.values(zoneVisits), 1)

  return (
    <div className="layout-map">
      <div className="layout-map-frame">
        <img src={layoutImageUrl()} alt="Store floor plan" className="layout-img" />
        {zones.map((z) => {
          const h = z.hotspot
          if (!h) return null
          const count =
            zoneVisits[z.zone_id] ??
            zoneVisits[z.label] ??
            0
          const intensity = count / max
          return (
            <button
              key={z.zone_id}
              type="button"
              className="layout-hotspot"
              style={{
                left: `${h.x * 100}%`,
                top: `${h.y * 100}%`,
                borderColor: z.color,
                background: `${z.color}${Math.round(40 + intensity * 120).toString(16).padStart(2, '0')}`,
              }}
              title={`${z.label}: ${count} visits`}
            >
              <span className="hotspot-count">{count}</span>
              <span className="hotspot-label">{z.label}</span>
            </button>
          )
        })}
      </div>
      <p className="layout-caption">
        Floor plan from <code>clips/store 2 - layout.png</code> — hotspots from sample events JSONL
      </p>
    </div>
  )
}
