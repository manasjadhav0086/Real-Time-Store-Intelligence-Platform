import type { SupabaseStatus } from '../hooks/useDashboard'
import { Panel } from './ui/Panel'
import { EmptyState } from './ui/EmptyState'

const TABLE_LABELS: Record<string, string> = {
  events: 'Events',
  visitor_sessions: 'Sessions',
  queue_snapshots: 'Queue',
  visitor_profiles: 'Profiles',
  transactions: 'Transactions',
}

export function SupabasePanel({ status }: { status: SupabaseStatus | null }) {
  if (!status?.configured) {
    return (
      <Panel title="Supabase" hint="PostgreSQL + Realtime">
        <EmptyState
          icon="⚙"
          message="Add SI_SUPABASE_URL and SI_SUPABASE_KEY to .env. Run supabase/schema.sql in the SQL Editor."
        />
      </Panel>
    )
  }

  if (!status.connected) {
    return (
      <Panel title="Supabase" hint="Connection error">
        <EmptyState icon="!" message={status.error ?? 'Could not reach Supabase'} />
      </Panel>
    )
  }

  const tables = status.tables ?? {}
  const realtime = status.realtime ?? []

  return (
    <Panel title="Supabase" hint={status.store_name ?? 'Connected'}>
      <div className="sb-grid">
        {Object.entries(tables).map(([key, count]) => (
          <div key={key} className="sb-table-card">
            <span className="sb-table-name">{TABLE_LABELS[key] ?? key}</span>
            <span className="sb-table-count">{count ?? '—'}</span>
            <span className="sb-table-key">{key}</span>
          </div>
        ))}
      </div>
      <div className="sb-realtime">
        <span className="sb-rt-label">Realtime channels</span>
        <div className="sb-rt-tags">
          {realtime.map((t) => (
            <span key={t} className="sb-rt-tag">{t}</span>
          ))}
        </div>
      </div>
    </Panel>
  )
}
