import { useEffect, useState } from 'react'
import { fetchShelfZones } from '../lib/api'
import { ShelfZone } from '../lib/supabase'

export function ShelfHeatmap({ visits }: { visits: Record<string, number> }) {
  const [zones, setZones] = useState<ShelfZone[]>([])

  useEffect(() => {
    fetchShelfZones()
      .then((data) => setZones(Array.isArray(data) ? data : []))
      .catch(console.error)
  }, [])

  const max = Math.max(...Object.values(visits), 1)

  return (
    <div className="shelf-grid">
      {zones.map((z) => {
        const count = visits[z.zone_id] || visits[z.label] || 0
        const intensity = count / max
        return (
          <div
            key={z.zone_id}
            className="shelf-card"
            style={{
              borderColor: z.color,
              background: `${z.color}${Math.round(intensity * 40 + 10).toString(16).padStart(2, '0')}`,
            }}
          >
            <div className="name">{z.label}</div>
            <div className="count" style={{ color: z.color }}>{count}</div>
            <div style={{ fontSize: '0.65rem', color: 'var(--muted)', marginTop: 4 }}>
              {z.category}
            </div>
          </div>
        )
      })}
    </div>
  )
}
