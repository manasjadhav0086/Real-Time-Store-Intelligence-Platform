import { Fragment } from 'react'
import { LiveStats } from '../hooks/useLiveData'
import { QueueSnapshot } from '../lib/supabase'

export function CustomerFlow({ stats, funnel }: { stats: LiveStats; funnel: Record<string, number> }) {
  const steps = [
    { label: 'Entry', num: stats.entries || funnel.entry || 0 },
    { label: 'Browse Zones', num: funnel.zone_visit || 0 },
    { label: 'Billing', num: funnel.billing || 0 },
    { label: 'Purchase', num: funnel.purchase || 0 },
    { label: 'Exit', num: stats.exits || 0 },
  ]

  return (
    <div className="flow-steps">
      {steps.map((s, i) => (
        <Fragment key={s.label}>
          {i > 0 && <span className="flow-arrow">→</span>}
          <div className="flow-step">
            <div className="num">{s.num}</div>
            <div className="lbl">{s.label}</div>
          </div>
        </Fragment>
      ))}
    </div>
  )
}

export function QueuePanel({ depth, history }: { depth: number; history: QueueSnapshot[] }) {
  const maxDepth = 10
  const pct = Math.min(100, (depth / maxDepth) * 100)
  const waitEst = depth * 90

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
        <span className="queue-depth-value">{depth}</span>
        <span style={{ color: 'var(--muted)', fontSize: '0.85rem' }}>
          ~{waitEst}s wait estimate
        </span>
      </div>
      <div className="queue-bar">
        <div className="queue-fill" style={{ width: `${pct}%` }} />
      </div>
      <div style={{ marginTop: '0.75rem', fontSize: '0.75rem', color: 'var(--muted)' }}>
        Recent: {history.slice(0, 5).map((h) => h.queue_depth).join(' → ') || '—'}
      </div>
    </div>
  )
}
