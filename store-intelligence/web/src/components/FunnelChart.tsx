type FunnelChartProps = {
  funnel: Record<string, number>
  exits: number
}

export function FunnelChart({ funnel, exits }: FunnelChartProps) {
  const steps = [
    { key: 'entry', label: 'Store entry', value: funnel.entry ?? 0, color: 'var(--purple-700)' },
    { key: 'zone_visit', label: 'Zone browse', value: funnel.zone_visit ?? 0, color: 'var(--purple-500)' },
    { key: 'billing', label: 'Billing', value: funnel.billing ?? 0, color: 'var(--orange)' },
    { key: 'purchase', label: 'Purchase', value: funnel.purchase ?? 0, color: 'var(--green)' },
    { key: 'exit', label: 'Exit', value: exits, color: 'var(--text-muted)' },
  ]
  const max = Math.max(...steps.map((s) => s.value), 1)

  return (
    <div className="funnel-chart">
      {steps.map((step, i) => {
        const pct = Math.round((step.value / max) * 100)
        const prev = steps[i - 1]?.value
        const drop =
          i > 0 && prev > 0 ? Math.round(((prev - step.value) / prev) * 100) : null
        return (
          <div key={step.key} className="funnel-row">
            <div className="funnel-meta">
              <span className="funnel-label">{step.label}</span>
              <span className="funnel-value">{step.value}</span>
              {drop != null && drop > 0 && (
                <span className="funnel-drop">−{drop}%</span>
              )}
            </div>
            <div className="funnel-track">
              <div
                className="funnel-fill"
                style={{ width: `${pct}%`, background: step.color }}
              />
            </div>
          </div>
        )
      })}
    </div>
  )
}
