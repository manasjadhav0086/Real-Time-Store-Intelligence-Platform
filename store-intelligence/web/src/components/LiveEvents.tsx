import { StoreEvent } from '../lib/supabase'
import { EmptyState } from './ui/EmptyState'

const LABELS: Record<string, string> = {
  ENTRY: 'Entry',
  EXIT: 'Exit',
  RETURNING_CUSTOMER: 'Returning',
  REENTRY: 'Re-entry',
  ZONE_ENTER: 'Zone enter',
  ZONE_EXIT: 'Zone exit',
  ZONE_DWELL: 'Dwell',
  BILLING_QUEUE_JOIN: 'Billing queue',
  BILLING_QUEUE_COMPLETED: 'Queue served',
  BILLING_QUEUE_ABANDONED: 'Queue abandoned',
  STAFF_FLAG: 'Staff',
  entry: 'Entry',
  exit: 'Exit',
  zone_entered: 'Zone enter',
  zone_exited: 'Zone exit',
  queue_completed: 'Queue served',
  queue_abandoned: 'Queue abandoned',
}

export function LiveEvents({ events }: { events: StoreEvent[] }) {
  if (!events.length) {
    return <EmptyState icon="⇄" message="Waiting for events from WebSocket or Supabase Realtime…" />
  }

  return (
    <div className="event-list">
      {events.map((ev) => (
        <div key={ev.event_id} className="event-item">
          <span className={`event-type et-${ev.event_type}`}>
            {LABELS[ev.event_type] || ev.event_type}
          </span>
          <span>
            {ev.visitor_id && <strong>{ev.visitor_id}</strong>}
            {ev.zone_id && ` → ${ev.zone_id}`}
            {ev.visit_type && ` (${ev.visit_type}${ev.group_size && ev.group_size > 1 ? ` ×${ev.group_size}` : ''})`}
            {ev.is_staff && ' [STAFF]'}
          </span>
          <span style={{ color: 'var(--muted)', fontSize: '0.7rem' }}>
            {new Date(ev.timestamp).toLocaleTimeString()}
          </span>
        </div>
      ))}
    </div>
  )
}
