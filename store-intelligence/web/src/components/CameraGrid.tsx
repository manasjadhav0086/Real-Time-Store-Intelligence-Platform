import { useEffect, useState } from 'react'
import { fetchStreams } from '../lib/api'
import { CameraFeed } from './CameraFeed'
import { EmptyState } from './ui/EmptyState'

type Camera = {
  camera_id: string
  camera_type: string
  zones: string[]
  label?: string
  clip?: string
  clip_file?: string
}

export function CameraGrid() {
  const [cameras, setCameras] = useState<Camera[]>([])

  useEffect(() => {
    fetchStreams()
      .then((data) => setCameras(Array.isArray(data) ? data : []))
      .catch(console.error)
  }, [])

  const order = ['CAM_3', 'CAM_ENTRY_1', 'CAM_ENTRY_2', 'CAM_1', 'CAM_2', 'CAM_4', 'CAM_5']
  const sorted = [...cameras].sort(
    (a, b) => order.indexOf(a.camera_id) - order.indexOf(b.camera_id)
  )

  if (!sorted.length) {
    return (
      <EmptyState
        icon="▣"
        message="No clips found — check ../clips/ for CAM 3 - entry.mp4, CAM 1 - zone.mp4, etc."
      />
    )
  }

  const entryCams = sorted.filter((c) => c.camera_type === 'ENTRY')
  const otherCams = sorted.filter((c) => c.camera_type !== 'ENTRY')

  const renderFeed = (cam: Camera) => (
    <CameraFeed
      key={cam.camera_id}
      cameraId={cam.camera_id}
      label={cam.label}
      cameraType={cam.camera_type}
      zones={cam.zones}
      clip={cam.clip}
    />
  )

  return (
    <div className="camera-sections">
      {entryCams.length > 0 && (
        <div className="camera-group">
          <h3 className="camera-group-title">Entry cameras ({entryCams.length} clips)</h3>
          <div className="camera-grid entry-grid">{entryCams.map(renderFeed)}</div>
        </div>
      )}
      {otherCams.length > 0 && (
        <div className="camera-group">
          <h3 className="camera-group-title">Floor & billing</h3>
          <div className="camera-grid">{otherCams.map(renderFeed)}</div>
        </div>
      )}
    </div>
  )
}
