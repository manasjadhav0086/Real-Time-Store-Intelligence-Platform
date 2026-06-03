import { useEffect, useState, useCallback } from 'react'
import { supabase, StoreEvent, VisitorSession, QueueSnapshot } from '../lib/supabase'
import { fetchStats, wsEventsUrl, fetchLiveEvents, fetchLiveSessions, fetchLiveQueue } from '../lib/api'
import { mergeZoneVisits, zoneVisitsFromEvents } from '../lib/zoneVisits'

export type LiveStats = {
  visitors: number
  staff: number
  solo: number
  groups: number
  entries: number
  exits: number
  queue_depth: number
  returning: number
  new_visitors: number
}

export function useLiveData() {
  const [events, setEvents] = useState<StoreEvent[]>([])
  const [sessions, setSessions] = useState<VisitorSession[]>([])
  const [stats, setStats] = useState<LiveStats>({
    visitors: 0, staff: 0, solo: 0, groups: 0, entries: 0, exits: 0, queue_depth: 0,
    returning: 0, new_visitors: 0,
  })
  const [queueHistory, setQueueHistory] = useState<QueueSnapshot[]>([])
  const [shelfVisits, setShelfVisits] = useState<Record<string, number>>({})
  const [connected, setConnected] = useState(false)

  const addEvent = useCallback((ev: StoreEvent) => {
    setEvents((prev) => [ev, ...prev].slice(0, 50))
    if (ev.event_type === 'ZONE_ENTER' && !ev.is_staff) {
      setShelfVisits((prev) => {
        const next = zoneVisitsFromEvents([ev])
        return mergeZoneVisits(prev, next)
      })
    }
    if (ev.queue_depth != null) {
      setQueueHistory((prev) => [
        { queue_depth: ev.queue_depth!, wait_estimate_seconds: 0, timestamp: ev.timestamp },
        ...prev,
      ].slice(0, 30))
    }
  }, [])

  // WebSocket from FastAPI
  useEffect(() => {
    let ws: WebSocket
    const connect = () => {
      ws = new WebSocket(wsEventsUrl())
      ws.onopen = () => setConnected(true)
      ws.onclose = () => { setConnected(false); setTimeout(connect, 3000) }
      ws.onmessage = (msg) => {
        const data = JSON.parse(msg.data)
        if (data.type === 'stats' && data.data && typeof data.data.visitors === 'number') {
          setStats(data.data)
        } else if (data.event_type) {
          addEvent(data as StoreEvent)
        }
      }
    }
    connect()
    const poll = setInterval(async () => {
      try { setStats(await fetchStats()) } catch { /* */ }
    }, 8000)
    return () => { ws?.close(); clearInterval(poll) }
  }, [addEvent])

  // Poll Supabase via backend API (service role stays server-side)
  useEffect(() => {
    const load = async () => {
      try {
        const [ev, sess, q] = await Promise.all([
          fetchLiveEvents(),
          fetchLiveSessions(),
          fetchLiveQueue(),
        ])
        if (Array.isArray(ev) && ev.length) {
          setEvents(ev)
          setShelfVisits(zoneVisitsFromEvents(ev))
        }
        if (Array.isArray(sess) && sess.length) setSessions(sess)
        if (Array.isArray(q) && q.length) setQueueHistory(q)
      } catch { /* API not ready */ }
    }
    load()
    const poll = setInterval(load, 10000)
    return () => clearInterval(poll)
  }, [])

  // Supabase Realtime (optional — requires anon key in web/.env)
  useEffect(() => {
    if (!supabase) return
    const sb = supabase

    sb.from('events').select('*').order('timestamp', { ascending: false }).limit(50)
      .then(({ data }: { data: StoreEvent[] | null }) => {
        if (data) {
          setEvents(data)
          setShelfVisits(zoneVisitsFromEvents(data))
        }
      })

    sb.from('visitor_sessions').select('*').order('entry_time', { ascending: false }).limit(20)
      .then(({ data }: { data: VisitorSession[] | null }) => { if (data) setSessions(data) })

    const ch = sb.channel('live')
      .on('postgres_changes', { event: 'INSERT', schema: 'public', table: 'events' }, (p: { new: StoreEvent }) => {
        addEvent(p.new)
      })
      .on('postgres_changes', { event: '*', schema: 'public', table: 'visitor_sessions' }, () => {
        sb.from('visitor_sessions').select('*').order('entry_time', { ascending: false }).limit(20)
          .then(({ data }: { data: VisitorSession[] | null }) => { if (data) setSessions(data) })
      })
      .on('postgres_changes', { event: 'INSERT', schema: 'public', table: 'queue_snapshots' }, (p: { new: QueueSnapshot }) => {
        setQueueHistory((prev) => [p.new, ...prev].slice(0, 30))
      })
      .subscribe()

    return () => { sb.removeChannel(ch) }
  }, [addEvent])

  return { events, sessions, stats, queueHistory, shelfVisits, connected }
}
