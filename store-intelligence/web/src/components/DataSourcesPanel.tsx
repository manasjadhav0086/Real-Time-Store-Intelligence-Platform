import { useEffect, useState } from 'react'
import { fetchManifest, type StoreManifest } from '../lib/api'
import { EmptyState } from './ui/EmptyState'

export function DataSourcesPanel() {
  const [manifest, setManifest] = useState<StoreManifest | null>(null)

  useEffect(() => {
    fetchManifest().then(setManifest).catch(console.error)
  }, [])

  if (!manifest) {
    return <EmptyState icon="◇" message="Loading asset manifest…" />
  }

  const inv = manifest.clips_inventory
  const events = manifest.data_files?.events_jsonl
  const pos = manifest.data_files?.pos_csv

  return (
    <div className="data-sources">
      <div className="ds-section">
        <h3 className="ds-title">CCTV clips</h3>
        <p className="ds-path">{inv?.clips_dir}</p>
        <ul className="ds-list">
          {inv?.videos.map((v) => (
            <li key={v.name}>
              <span className="ds-file">{v.name}</span>
              <span className="ds-meta">{v.size_mb} MB</span>
            </li>
          ))}
        </ul>
      </div>

      <div className="ds-section">
        <h3 className="ds-title">Store layouts</h3>
        <ul className="ds-list">
          {inv?.layouts.map((l) => (
            <li key={l.name}>
              <span className="ds-file">{l.name}</span>
              {l.name === manifest.layout_file && (
                <span className="ds-badge">Active</span>
              )}
            </li>
          ))}
        </ul>
        {manifest.layout?.description && (
          <p className="ds-desc">{manifest.layout.description}</p>
        )}
      </div>

      <div className="ds-section">
        <h3 className="ds-title">data-provided</h3>
        <ul className="ds-list">
          <li>
            <span className="ds-file">sample_events JSONL</span>
            <span className={`ds-status ${events?.exists ? 'ok' : ''}`}>
              {events?.exists ? 'Linked' : 'Missing'}
            </span>
          </li>
          <li>
            <span className="ds-file">POS transactions CSV</span>
            <span className={`ds-status ${pos?.exists ? 'ok' : ''}`}>
              {pos?.exists ? 'Linked' : 'Missing'}
            </span>
          </li>
        </ul>
      </div>

      <div className="ds-section">
        <h3 className="ds-title">Cameras → clips</h3>
        <ul className="ds-list ds-cameras">
          {manifest.cameras_resolved?.map((c) => (
            <li key={c.camera_id}>
              <strong>{c.camera_id}</strong> {c.label}
              <br />
              <span className="ds-meta">{c.clip}</span>
              {!c.clip_available && <span className="ds-warn"> file missing</span>}
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}
