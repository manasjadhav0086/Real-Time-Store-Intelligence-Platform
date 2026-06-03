import { useEffect, useRef, useState } from 'react'
import { mjpegUrl, startStream } from '../lib/api'

type CameraFeedProps = {
  cameraId: string
  label?: string
  cameraType: string
  zones?: string[]
  clip?: string
}

export function CameraFeed({ cameraId, label, cameraType, zones, clip }: CameraFeedProps) {
  const rootRef = useRef<HTMLDivElement>(null)
  const [active, setActive] = useState(false)

  useEffect(() => {
    const el = rootRef.current
    if (!el) return
    const obs = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setActive(true)
          obs.disconnect()
        }
      },
      { rootMargin: '120px' }
    )
    obs.observe(el)
    return () => obs.disconnect()
  }, [])

  useEffect(() => {
    if (!active) return
    startStream(cameraId).catch(console.error)
  }, [active, cameraId])

  return (
    <div ref={rootRef} className="camera-feed">
      {active ? (
        <img src={mjpegUrl(cameraId)} alt={label ?? cameraId} loading="lazy" decoding="async" />
      ) : (
        <div className="camera-placeholder">Loading {label ?? cameraId}…</div>
      )}
      <span className="camera-label">{label ?? cameraId}</span>
      <span className={`camera-type type-${cameraType}`}>{cameraType}</span>
      {clip && <span className="camera-clip">{clip}</span>}
      {zones?.[0] && <span className="camera-zone">{zones[0]}</span>}
    </div>
  )
}
