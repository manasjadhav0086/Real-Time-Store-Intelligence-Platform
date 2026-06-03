import { VisitorSession } from '../lib/supabase'
import { EmptyState } from './ui/EmptyState'

function fmtTime(iso: string | null) {
  if (!iso) return '—'
  return new Date(iso).toLocaleTimeString()
}

function dwell(entry: string | null, exit: string | null) {
  if (!entry) return '—'
  const end = exit ? new Date(exit) : new Date()
  const sec = Math.round((end.getTime() - new Date(entry).getTime()) / 1000)
  if (sec < 60) return `${sec}s`
  return `${Math.floor(sec / 60)}m ${sec % 60}s`
}

export function SessionTable({ sessions }: { sessions: VisitorSession[] }) {
  const customers = sessions.filter((s) => !s.is_staff)
  if (!customers.length) {
    return <EmptyState icon="◎" message="No visitor sessions yet — synced to Supabase visitor_sessions." />
  }

  return (
    <table className="session-table">
      <thead>
        <tr>
          <th>Visitor</th>
          <th>Type</th>
          <th>Entry</th>
          <th>Billing</th>
          <th>Exit</th>
          <th>Dwell</th>
          <th>→ Purchase</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>
        {customers.map((s) => (
          <tr key={s.session_id}>
            <td><strong>{s.visitor_id}</strong>
              {s.is_returning && (
                <span className="badge badge-returning-customer" style={{ marginLeft: 6 }}>↩ returning</span>
              )}
            </td>
            <td>
              <span className={`badge badge-${s.visit_type}`}>
                {s.visit_type}{s.group_size > 1 ? ` (${s.group_size})` : ''}
              </span>
            </td>
            <td>{fmtTime(s.entry_time)}</td>
            <td>{fmtTime(s.billing_time)}</td>
            <td>{fmtTime(s.exit_time)}</td>
            <td>{dwell(s.entry_time, s.exit_time)}</td>
            <td>
              {s.entry_to_purchase_seconds != null
                ? `${s.entry_to_purchase_seconds}s`
                : s.purchase_flag ? '✓' : '—'}
            </td>
            <td>
              <span className={`badge badge-${s.status === 'active' ? 'active' : 'solo'}`}>
                {s.status}
              </span>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
