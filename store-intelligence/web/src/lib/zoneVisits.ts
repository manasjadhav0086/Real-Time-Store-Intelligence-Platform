import type { StoreEvent } from './supabase'

/** Build zone visit counts from Supabase events (label = zone_name or zone_id). */
export function zoneVisitsFromEvents(events: StoreEvent[]): Record<string, number> {
  const counts: Record<string, number> = {}
  for (const ev of events) {
    if (ev.event_type !== 'ZONE_ENTER' || ev.is_staff) continue
    const meta =
      ev.metadata && typeof ev.metadata === 'object'
        ? (ev.metadata as Record<string, unknown>)
        : {}
    const label = String(meta.zone_name || ev.zone_id || '').trim()
    if (!label) continue
    counts[label] = (counts[label] || 0) + 1
  }
  return counts
}

export function mergeZoneVisits(
  ...sources: Array<Record<string, number> | undefined>
): Record<string, number> {
  const out: Record<string, number> = {}
  for (const src of sources) {
    if (!src) continue
    for (const [k, v] of Object.entries(src)) {
      out[k] = (out[k] || 0) + v
    }
  }
  return out
}

export function mergeFunnel(
  funnel: Record<string, number>,
  journey?: {
    entry?: number
    zone_browse?: number
    billing?: number
    purchase?: number
  }
): Record<string, number> {
  return {
    entry: funnel.entry || journey?.entry || 0,
    zone_visit: funnel.zone_visit || journey?.zone_browse || 0,
    billing: funnel.billing || journey?.billing || 0,
    purchase: funnel.purchase || journey?.purchase || 0,
  }
}
