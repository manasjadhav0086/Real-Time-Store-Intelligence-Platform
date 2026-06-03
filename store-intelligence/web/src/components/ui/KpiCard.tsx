type KpiCardProps = {
  label: string
  value: string | number
  sub?: string
  variant?: 'default' | 'primary' | 'success' | 'warning' | 'accent'
  icon?: string
}

export function KpiCard({ label, value, sub, variant = 'default', icon }: KpiCardProps) {
  return (
    <div className={`kpi-card kpi-${variant}`}>
      {icon && <span className="kpi-icon" aria-hidden>{icon}</span>}
      <span className="kpi-label">{label}</span>
      <span className="kpi-value">{value}</span>
      {sub && <span className="kpi-sub">{sub}</span>}
    </div>
  )
}
