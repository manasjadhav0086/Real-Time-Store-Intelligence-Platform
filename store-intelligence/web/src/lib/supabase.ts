import { createClient, SupabaseClient } from '@supabase/supabase-js'

const url = import.meta.env.VITE_SUPABASE_URL || ''
const key = import.meta.env.VITE_SUPABASE_ANON_KEY || ''

export const supabase: SupabaseClient | null =
  url && key ? createClient(url, key) : null

export type VisitorSession = {
  session_id: string
  visitor_id: string
  visit_type: 'solo' | 'group'
  group_size: number
  is_staff: boolean
  is_returning?: boolean
  visit_count?: number
  recognition_method?: string
  entry_time: string | null
  exit_time: string | null
  billing_time: string | null
  purchase_time: string | null
  entry_to_purchase_seconds: number | null
  purchase_flag: boolean
  zones_visited: string[]
  status: string
}

export type StoreEvent = {
  event_id: string
  event_type: string
  visitor_id: string | null
  timestamp: string
  zone_id: string | null
  shelf_category: string | null
  is_staff: boolean
  visit_type: string | null
  group_size: number | null
  queue_depth: number | null
  camera_id: string | null
  metadata?: Record<string, unknown> | null
}

export type QueueSnapshot = {
  queue_depth: number
  wait_estimate_seconds: number
  timestamp: string
}

export type ShelfZone = {
  zone_id: string
  label: string
  category: string
  color: string
  brands: string[]
}
