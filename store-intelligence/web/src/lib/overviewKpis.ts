import type { BehaviorAnalytics, PosSummary, ProviderJsonlSummary } from './api'
import type { LiveStats } from '../hooks/useLiveData'

/** Visitor / camera KPIs — excludes file-based POS & JSONL. */
export function buildOverviewKpis(
  behavior: BehaviorAnalytics | null | undefined,
  stats: LiveStats,
  metrics: { conversion_rate: number },
  providerPos?: PosSummary | null
) {
  const bv = behavior?.visitor_kpis
  const bj = behavior?.journey
  const entries = bv?.total_entries ?? stats.entries ?? bj?.entry ?? 0
  const unique =
    (bv?.unique_visitors ?? 0) > 0
      ? bv!.unique_visitors
      : Math.max(stats.visitors ?? 0, bj?.entry ?? 0, entries)

  const solo = (bv?.solo_visitors ?? 0) > 0 ? bv!.solo_visitors : (bj?.solo ?? stats.solo ?? 0)
  const groups = (bv?.group_visitors ?? 0) > 0 ? bv!.group_visitors : (bj?.group ?? stats.groups ?? 0)

  const conversion =
    (bj?.overall_conversion_rate ?? 0) > 0
      ? `${bj!.overall_conversion_rate}%`
      : `${metrics.conversion_rate}%`

  const purchaseCount = bj?.purchase ?? 0

  return {
    unique,
    entries,
    solo,
    groups,
    conversion,
    purchaseCount,
    posOrders: providerPos?.orders ?? 0,
    posRevenue: providerPos?.revenue ?? 0,
    queueAbandon: behavior ? `${behavior.queue.abandonment_rate}%` : '—',
  }
}

export function providerJsonlCount(jsonl?: ProviderJsonlSummary | null): number {
  if (!jsonl) return 0
  return jsonl.event_count ?? 0
}
