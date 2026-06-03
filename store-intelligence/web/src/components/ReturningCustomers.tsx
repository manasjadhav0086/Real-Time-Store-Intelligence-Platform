import { useEffect, useState } from 'react'
import { fetchReturningCustomers } from '../lib/api'
import { EmptyState } from './ui/EmptyState'

type ReturningProfile = {
  visitor_id: string
  visit_count: number
  last_seen: string | null
  first_seen?: string | null
  recognition_method?: string
  last_confidence?: number
}

export function ReturningCustomers() {
  const [profiles, setProfiles] = useState<ReturningProfile[]>([])

  useEffect(() => {
    const load = () => fetchReturningCustomers().then((data) => {
      if (Array.isArray(data)) setProfiles(data)
    }).catch(console.error)
    load()
    const t = setInterval(load, 8000)
    return () => clearInterval(t)
  }, [])

  if (!profiles.length) {
    return <EmptyState icon="↩" message="No returning customers yet — face/body match writes to visitor_profiles." />
  }

  return (
    <div className="returning-list">
      {profiles.map((p) => (
        <div key={p.visitor_id} className="returning-item">
          <div>
            <strong>{p.visitor_id}</strong>
            <span className="badge badge-returning">{p.visit_count} visits</span>
          </div>
          <div className="returning-meta">
            {p.recognition_method && (
              <span>{p.recognition_method.replace('_', ' ')}</span>
            )}
            {p.last_confidence != null && (
              <span>{Math.round(p.last_confidence * 100)}% match</span>
            )}
            {p.last_seen && (
              <span>Last: {new Date(p.last_seen).toLocaleTimeString()}</span>
            )}
          </div>
        </div>
      ))}
    </div>
  )
}
