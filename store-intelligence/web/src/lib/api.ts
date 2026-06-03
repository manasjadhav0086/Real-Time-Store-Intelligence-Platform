/** Base URL — empty string uses Vite dev proxy (recommended) or same-origin in prod */
const API = import.meta.env.VITE_API_URL ?? ''

async function get<T>(path: string, fallback: T): Promise<T> {
  try {
    const r = await fetch(`${API}${path}`)
    if (!r.ok) return fallback
    const data = await r.json()
    return data ?? fallback
  } catch {
    return fallback
  }
}

export type StoreManifest = {
  store_id: string
  store_name: string
  city?: string
  layout?: { primary?: string; description?: string }
  layout_file?: string
  data_sources?: Record<string, string>
  data_files?: {
    events_jsonl?: { path: string | null; exists: boolean }
    pos_csv?: { path: string | null; exists: boolean }
  }
  clips_inventory?: {
    clips_dir: string
    videos: Array<{ name: string; size_mb: number }>
    layouts: Array<{ name: string }>
  }
  cameras_resolved?: Array<{
    camera_id: string
    camera_type: string
    label: string
    zones: string[]
    clip: string
    clip_available: boolean
  }>
  provider_zones?: Array<{
    zone_id: string
    label: string
    zone_type: string
    color: string
    hotspot: { x: number; y: number }
  }>
}

export type ProviderZone = {
  zone_id: string
  label: string
  zone_type: string
  color: string
  hotspot?: { x: number; y: number }
}

export async function fetchManifest(): Promise<StoreManifest | null> {
  return get<StoreManifest | null>('/assets/manifest', null)
}

export async function fetchProviderZones(): Promise<ProviderZone[]> {
  const data = await get<{ provider_zones: ProviderZone[] }>('/assets/zones', { provider_zones: [] })
  return data.provider_zones ?? []
}

export function layoutImageUrl() {
  return `${API}/assets/layout`
}

export async function fetchStreams() {
  return get('/streams', [] as Array<{
    camera_id: string
    camera_type: string
    zones: string[]
    label?: string
    clip?: string
    clip_file?: string
    clip_available?: boolean
    entry_primary?: boolean
  }>)
}

export async function startStreams() {
  return startStream()
}

export async function startStream(cameraId?: string) {
  try {
    const q = cameraId ? `?camera_id=${encodeURIComponent(cameraId)}` : ''
    const r = await fetch(`${API}/streams/start${q}`, { method: 'POST' })
    if (!r.ok) return { status: 'error' }
    return r.json()
  } catch {
    return { status: 'error' }
  }
}

export async function fetchStats() {
  return get('/streams/stats', {
    visitors: 0,
    staff: 0,
    solo: 0,
    groups: 0,
    entries: 0,
    exits: 0,
    queue_depth: 0,
    returning: 0,
    new_visitors: 0,
  })
}

export async function fetchShelfZones() {
  return get('/shelf-zones', [] as Array<{
    zone_id: string
    label: string
    category: string
    color: string
    brands: string[]
  }>)
}

export async function fetchFunnel(storeId = 'ST1008') {
  return get(`/stores/${storeId}/funnel`, {} as Record<string, number>)
}

export type StoreMetrics = {
  unique_visitors: number
  conversion_rate: number
  avg_dwell_time: number
  queue_depth: number
  abandonment_rate: number
}

export async function fetchMetrics(storeId = 'ST1008'): Promise<StoreMetrics> {
  return get(`/stores/${storeId}/metrics`, {
    unique_visitors: 0,
    conversion_rate: 0,
    avg_dwell_time: 0,
    queue_depth: 0,
    abandonment_rate: 0,
  })
}

export type PosSummary = {
  store_id: string
  orders: number
  revenue: number
  avg_basket: number
  top_brands: Array<{ brand: string; revenue: number }>
  hourly_revenue: Record<string, number>
  linked?: boolean
  source?: string
  camera_independent?: boolean
  path?: string | null
}

export async function fetchPosSummary(storeId = 'ST1008'): Promise<PosSummary> {
  return get(`/stores/${storeId}/pos/summary`, {
    store_id: storeId,
    orders: 0,
    revenue: 0,
    avg_basket: 0,
    top_brands: [],
    hourly_revenue: {},
  })
}

export function wsEventsUrl() {
  if (import.meta.env.VITE_WS_URL) return import.meta.env.VITE_WS_URL
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${window.location.host}/ws/events`
}

export function mjpegUrl(cameraId: string) {
  return `${API}/streams/${cameraId}/mjpeg`
}

export async function fetchLiveEvents() {
  return get('/live/events', [])
}

export async function fetchLiveSessions() {
  return get('/live/sessions', [])
}

export async function fetchLiveQueue() {
  return get('/live/queue', [])
}

export async function fetchReturningCustomers() {
  return get('/live/returning-customers', [] as Array<{
    visitor_id: string
    visit_count: number
    last_seen: string | null
    recognition_method: string
    last_confidence: number
  }>)
}

export type SupabaseStatusResponse = {
  connected?: boolean
  configured?: boolean
  stores?: Array<{ id: string; name: string; city?: string }>
  error?: string
}

export async function fetchSupabaseStatus(): Promise<SupabaseStatusResponse> {
  return get('/live/status', { configured: false, connected: false })
}

export type ProviderJsonlSummary = {
  linked: boolean
  source: string
  camera_independent: boolean
  path: string | null
  event_count: number
  entry_count: number
  exit_count?: number
  zone_enter_count?: number
  zone_exit_count?: number
  queue_event_count?: number
}

export type ProviderDashboardData = {
  jsonl: ProviderJsonlSummary
  pos: PosSummary & {
    linked?: boolean
    source?: string
    camera_independent?: boolean
    path?: string | null
  }
}

export type BehaviorAnalytics = {
  store_id: string
  visitor_kpis: {
    unique_visitors: number
    total_entries: number
    total_exits: number
    solo_visitors: number
    group_visitors: number
    avg_group_size: number
    returning: number
    staff_events: number
  }
  journey: {
    entry: number
    solo: number
    group: number
    zone_browse: number
    billing: number
    queue_served: number
    queue_abandoned: number
    purchase: number
    exit: number
    entry_to_zone_rate: number
    zone_to_billing_rate: number
    billing_to_purchase_rate: number
    overall_conversion_rate: number
  }
  entry_to_purchase: {
    avg_seconds: number | null
    min_seconds: number | null
    max_seconds: number | null
    samples: number
  }
  event_breakdown: Array<{ event_type: string; label: string; count: number }>
  total_events: number
  queue: {
    completed: number
    abandoned: number
    avg_wait_seconds: number
    abandonment_rate: number
  }
  zones: Array<{ zone: string; visits: number; avg_dwell_seconds: number; total_dwell_seconds: number }>
  demographics: { gender: Record<string, number>; age_bucket: Record<string, number> }
  visitor_journeys: Array<{
    visitor_id: string
    visit_type: string
    group_size: number
    gender?: string
    age_bucket?: string
    zones_visited: string[]
    steps: string[]
    event_count: number
    purchased: boolean
  }>
  pos_link: { orders: number; revenue: number }
}

export async function fetchBehavior(storeId = 'ST1008'): Promise<BehaviorAnalytics | null> {
  return get(`/stores/${storeId}/behavior`, null)
}

export async function fetchDashboard(storeId = 'ST1008') {
  return get(`/live/dashboard?store_id=${storeId}`, {
    store_id: storeId,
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
      store_id: storeId,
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
        store_id: storeId,
        orders: 0,
        revenue: 0,
        avg_basket: 0,
        top_brands: [],
        hourly_revenue: {},
        linked: false,
      },
    },
  })
}
