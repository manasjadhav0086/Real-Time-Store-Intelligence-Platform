const DASHBOARD_NAV = [
  { id: 'overview', label: 'Overview', icon: '◉' },
  { id: 'cameras', label: 'Live cameras', icon: '▣' },
  { id: 'analytics', label: 'Analytics', icon: '◫' },
  { id: 'pos', label: 'POS & revenue', icon: '₹' },
  { id: 'customers', label: 'Customers', icon: '◎' },
  { id: 'data', label: 'Data & events', icon: '⇄' },
  { id: 'behavior', label: 'Visitor behaviour', icon: '◈' },
] as const

export type DashboardSectionId = (typeof DASHBOARD_NAV)[number]['id']
export type AppView = 'dashboard' | 'sources'

type SidebarProps = {
  view: AppView
  activeSection: DashboardSectionId
  onViewChange: (view: AppView) => void
  onSectionChange: (id: DashboardSectionId) => void
  storeName?: string
}

export function Sidebar({
  view,
  activeSection,
  onViewChange,
  onSectionChange,
  storeName,
}: SidebarProps) {
  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <div className="sidebar-logo">P</div>
        <div>
          <div className="sidebar-title">Store Intelligence</div>
          <div className="sidebar-store">{storeName ?? 'Brigade Road'}</div>
        </div>
      </div>

      <nav className="sidebar-nav">
        <button
          type="button"
          className={`nav-item nav-item-root ${view === 'dashboard' ? 'active' : ''}`}
          onClick={() => onViewChange('dashboard')}
        >
          <span className="nav-icon" aria-hidden>▦</span>
          Dashboard
        </button>

        {view === 'dashboard' && (
          <div className="sidebar-subnav">
            {DASHBOARD_NAV.map((item) => (
              <button
                key={item.id}
                type="button"
                className={`nav-item nav-item-sub ${activeSection === item.id ? 'active' : ''}`}
                onClick={() => onSectionChange(item.id)}
              >
                <span className="nav-icon" aria-hidden>{item.icon}</span>
                {item.label}
              </button>
            ))}
          </div>
        )}

        <button
          type="button"
          className={`nav-item nav-item-root nav-item-sources ${view === 'sources' ? 'active' : ''}`}
          onClick={() => onViewChange('sources')}
        >
          <span className="nav-icon" aria-hidden>⌗</span>
          Store plan & sources
        </button>
      </nav>

      {view === 'sources' && (
        <div className="sidebar-footer">
          <div className="stack-label">Asset paths</div>
          <div className="stack-item">
            <span className="stack-dot cv" />
            ../clips · CCTV + layout PNG
          </div>
          <div className="stack-item">
            <span className="stack-dot api" />
            ../data-provided · JSONL + POS
          </div>
          <div className="stack-item">
            <span className="stack-dot supabase" />
            Supabase · events · sessions
          </div>
        </div>
      )}
    </aside>
  )
}

export const DASHBOARD_SECTIONS: DashboardSectionId[] = DASHBOARD_NAV.map((n) => n.id)
