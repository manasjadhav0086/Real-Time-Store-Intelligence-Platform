import type { BehaviorAnalytics } from '../../lib/api'
import { KpiCard } from '../ui/KpiCard'
import { EmptyState } from '../ui/EmptyState'

type Props = { data: BehaviorAnalytics | null }

export function BehaviorDashboard({ data }: Props) {
  if (!data || data.total_events === 0) {
    return (
      <EmptyState
        icon="◉"
        message="No behaviour events in Supabase yet. Seed from data-provided JSONL or run live CCTV."
      />
    )
  }

  const v = data.visitor_kpis
  const j = data.journey
  const maxEvent = Math.max(...data.event_breakdown.map((e) => e.count), 1)

  return (
    <div className="behavior-dashboard">
      <div className="behavior-section">
        <h3 className="behavior-heading">Visitor KPIs</h3>
        <div className="kpi-grid">
          <KpiCard variant="primary" icon="👥" label="Unique visitors" value={v.unique_visitors} sub={`${v.total_entries} entries`} />
          <KpiCard icon="🚶" label="Solo visitors" value={v.solo_visitors} sub={`${j.solo} entries`} />
          <KpiCard icon="👫" label="Group visitors" value={v.group_visitors} sub={v.avg_group_size ? `avg size ${v.avg_group_size}` : undefined} variant="accent" />
          <KpiCard icon="🚪" label="Exits" value={v.total_exits} />
          <KpiCard icon="↩" label="Returning" value={v.returning} />
          <KpiCard icon="🛒" label="Purchased" value={j.purchase} sub={`${j.overall_conversion_rate}% conversion`} variant="success" />
        </div>
      </div>

      <div className="behavior-section">
        <h3 className="behavior-heading">Entry → Purchase journey</h3>
        <div className="journey-pipeline">
          {[
            { label: 'Entry', value: j.entry, pct: 100 },
            { label: 'Solo', value: j.solo, pct: j.entry ? (j.solo / j.entry) * 100 : 0 },
            { label: 'Group', value: j.group, pct: j.entry ? (j.group / j.entry) * 100 : 0 },
            { label: 'Zone browse', value: j.zone_browse, pct: j.entry_to_zone_rate },
            { label: 'Billing', value: j.billing, pct: j.zone_to_billing_rate },
            { label: 'Queue served', value: j.queue_served, pct: null },
            { label: 'Purchase', value: j.purchase, pct: j.overall_conversion_rate },
            { label: 'Exit', value: j.exit, pct: null },
          ].map((step, i, arr) => (
            <div key={step.label} className="journey-step-wrap">
              {i > 0 && <span className="journey-arrow">→</span>}
              <div className="journey-step-card">
                <span className="journey-step-val">{step.value}</span>
                <span className="journey-step-lbl">{step.label}</span>
                {step.pct != null && step.label !== 'Entry' && (
                  <span className="journey-step-pct">{step.pct}% of entry</span>
                )}
              </div>
            </div>
          ))}
        </div>
        {data.entry_to_purchase.avg_seconds != null && (
          <p className="behavior-note">
            Avg entry → purchase: <strong>{data.entry_to_purchase.avg_seconds}s</strong>
            {data.entry_to_purchase.samples > 0 && ` (${data.entry_to_purchase.samples} sessions)`}
          </p>
        )}
      </div>

      <div className="grid-2">
        <div className="behavior-section">
          <h3 className="behavior-heading">Every store event</h3>
          <div className="event-bars">
            {data.event_breakdown.map((e) => (
              <div key={e.event_type} className="event-bar-row">
                <span className="event-bar-label">{e.label}</span>
                <div className="event-bar-track">
                  <div
                    className="event-bar-fill"
                    style={{ width: `${(e.count / maxEvent) * 100}%` }}
                  />
                </div>
                <span className="event-bar-count">{e.count}</span>
              </div>
            ))}
          </div>
          <p className="behavior-note">{data.total_events} customer events tracked</p>
        </div>

        <div className="behavior-section">
          <h3 className="behavior-heading">Queue behaviour</h3>
          <div className="queue-stats-grid">
            <div className="queue-stat success">
              <span className="qs-val">{data.queue.completed}</span>
              <span className="qs-lbl">Served</span>
            </div>
            <div className="queue-stat warn">
              <span className="qs-val">{data.queue.abandoned}</span>
              <span className="qs-lbl">Abandoned</span>
            </div>
            <div className="queue-stat">
              <span className="qs-val">{data.queue.avg_wait_seconds}s</span>
              <span className="qs-lbl">Avg wait</span>
            </div>
            <div className="queue-stat">
              <span className="qs-val">{data.queue.abandonment_rate}%</span>
              <span className="qs-lbl">Abandon rate</span>
            </div>
          </div>

          <h3 className="behavior-heading" style={{ marginTop: '1.25rem' }}>Zone dwell</h3>
          <table className="zone-table">
            <thead>
              <tr>
                <th>Zone</th>
                <th>Visits</th>
                <th>Avg dwell</th>
              </tr>
            </thead>
            <tbody>
              {data.zones.map((z) => (
                <tr key={z.zone}>
                  <td>{z.zone}</td>
                  <td>{z.visits}</td>
                  <td>{z.avg_dwell_seconds > 0 ? `${z.avg_dwell_seconds}s` : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {(Object.keys(data.demographics.gender).length > 0 ||
        Object.keys(data.demographics.age_bucket).length > 0) && (
        <div className="behavior-section">
          <h3 className="behavior-heading">Demographics (from entry events)</h3>
          <div className="demo-chips">
            {Object.entries(data.demographics.gender).map(([k, n]) => (
              <span key={k} className="demo-chip">{k}: {n}</span>
            ))}
            {Object.entries(data.demographics.age_bucket).map(([k, n]) => (
              <span key={k} className="demo-chip age">{k}: {n}</span>
            ))}
          </div>
        </div>
      )}

      <div className="behavior-section">
        <h3 className="behavior-heading">Visitor journey paths</h3>
        <div className="journey-cards">
          {data.visitor_journeys.map((vj) => (
            <div key={vj.visitor_id} className={`journey-card ${vj.purchased ? 'purchased' : ''}`}>
              <div className="jc-head">
                <strong>{vj.visitor_id}</strong>
                <span className={`badge badge-${vj.visit_type === 'group' ? 'group' : 'solo'}`}>
                  {vj.visit_type}
                  {vj.group_size > 1 ? ` ×${vj.group_size}` : ''}
                </span>
                {vj.purchased && <span className="badge badge-active">Purchased</span>}
              </div>
              {(vj.gender || vj.age_bucket) && (
                <div className="jc-meta">
                  {vj.gender && <span>{vj.gender}</span>}
                  {vj.age_bucket && <span>{vj.age_bucket}</span>}
                </div>
              )}
              <ol className="jc-steps">
                {vj.steps.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ol>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
