import { EmptyState } from './ui/EmptyState'

export type PosSummary = {
  store_id: string
  orders: number
  revenue: number
  avg_basket: number
  top_brands: Array<{ brand: string; revenue: number }>
  hourly_revenue: Record<string, number>
}

function formatInr(n: number) {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(n)
}

export function PosPanel({ summary }: { summary: PosSummary | null }) {
  if (!summary || summary.orders === 0) {
    return <EmptyState icon="₹" message="No POS transactions — load pos_sample.csv or sync transactions table in Supabase." />
  }

  const hours = Object.entries(summary.hourly_revenue)
  const maxHour = Math.max(...hours.map(([, v]) => v), 1)

  return (
    <div className="pos-panel">
      <div className="pos-kpis">
        <div className="pos-kpi">
          <span className="pos-kpi-label">Revenue</span>
          <span className="pos-kpi-value">{formatInr(summary.revenue)}</span>
        </div>
        <div className="pos-kpi">
          <span className="pos-kpi-label">Orders</span>
          <span className="pos-kpi-value">{summary.orders}</span>
        </div>
        <div className="pos-kpi">
          <span className="pos-kpi-label">Avg basket</span>
          <span className="pos-kpi-value">{formatInr(summary.avg_basket)}</span>
        </div>
      </div>

      <div className="pos-section">
        <div className="pos-section-title">Top brands</div>
        <ul className="brand-list">
          {summary.top_brands.map((b) => (
            <li key={b.brand}>
              <span>{b.brand}</span>
              <span>{formatInr(b.revenue)}</span>
            </li>
          ))}
        </ul>
      </div>

      {hours.length > 0 && (
        <div className="pos-section">
          <div className="pos-section-title">Revenue by hour</div>
          <div className="hourly-bars">
            {hours.map(([h, v]) => (
              <div key={h} className="hourly-bar-wrap" title={`${h}:00 — ${formatInr(v)}`}>
                <div
                  className="hourly-bar"
                  style={{ height: `${Math.max(8, (v / maxHour) * 100)}%` }}
                />
                <span className="hourly-label">{h}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
