import { useEffect, useState, useCallback } from 'react'
import { fetchDashboard, fetchSupabaseStatus } from '../lib/api'
import type { BehaviorAnalytics, PosSummary, ProviderDashboardData } from '../lib/api'
import type { LiveStats } from './useLiveData'

export type SupabaseStatus = {
  connected?: boolean
  configured?: boolean
  store_name?: string
  error?: string
  tables?: Record<string, number | null>
  realtime?: string[]
}

export type DashboardData = {
  store_id: string
  supabase: SupabaseStatus
  analytics: {
    metrics: {
      unique_visitors: number
      conversion_rate: number
      avg_dwell_time: number
      queue_depth: number
      abandonment_rate: number
    }
    funnel: Record<string, number>
    zone_visits?: Record<string, number>
  }
  pos: PosSummary
  provider?: ProviderDashboardData
  streams: LiveStats & { cameras?: Record<string, unknown> }
  behavior?: BehaviorAnalytics | null
}

const EMPTY_DASHBOARD: DashboardData = {
  store_id: 'ST1008',
  supabase: { connected: false, configured: false, tables: {} },
  analytics: {
    metrics: {
      unique_visitors: 0,
      conversion_rate: 0,
      avg_dwell_time: 0,
      queue_depth: 0,
      abandonment_rate: 0,
    },
    funnel: {},
    zone_visits: {},
  },
  pos: {
    store_id: 'ST1008',
    orders: 0,
    revenue: 0,
    avg_basket: 0,
    top_brands: [],
    hourly_revenue: {},
  },
  streams: {
    visitors: 0,
    staff: 0,
    solo: 0,
    groups: 0,
    entries: 0,
    exits: 0,
    queue_depth: 0,
    returning: 0,
    new_visitors: 0,
  },
  provider: {
    jsonl: {
      linked: false,
      source: 'data-provided',
      camera_independent: true,
      path: null,
      event_count: 0,
      entry_count: 0,
    },
    pos: {
      store_id: 'ST1008',
      orders: 0,
      revenue: 0,
      avg_basket: 0,
      top_brands: [],
      hourly_revenue: {},
      linked: false,
    },
  },
}

export function useDashboard(storeId = 'ST1008') {
  const [data, setData] = useState<DashboardData>(EMPTY_DASHBOARD)
  const [status, setStatus] = useState<SupabaseStatus | null>(null)

  const refresh = useCallback(async () => {
    try {
      const [dash, st] = await Promise.all([
        fetchDashboard(storeId),
        fetchSupabaseStatus(),
      ])
      if (dash && typeof dash === 'object' && 'analytics' in (dash as object)) {
        setData(dash as DashboardData)
      }
      if (st) setStatus(st as SupabaseStatus)
    } catch {
      /* API offline */
    }
  }, [storeId])

  useEffect(() => {
    refresh()
    const t = setInterval(refresh, 8000)
    return () => clearInterval(t)
  }, [refresh])

  return { data, status: status ?? data.supabase, refresh }
}
