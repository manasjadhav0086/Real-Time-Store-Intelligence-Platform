import { Panel } from './ui/Panel'
import { StoreLayoutMap } from './StoreLayoutMap'
import { DataSourcesPanel } from './DataSourcesPanel'
import { SupabasePanel } from './SupabasePanel'
import type { SupabaseStatus } from '../hooks/useDashboard'

type StorePlanSourcesSectionProps = {
  zoneVisits: Record<string, number>
  supabaseStatus: SupabaseStatus
  storeName?: string
  videoCount?: number
}

export function StorePlanSourcesSection({
  zoneVisits,
  supabaseStatus,
  storeName,
  videoCount,
}: StorePlanSourcesSectionProps) {
  return (
    <>
      <div className="section-head">
        <h2>Store plan & data sources</h2>
        <p>
          Floor layout for <strong>{storeName ?? 'Brigade Road'}</strong>, zone hotspots from provider
          events, and every local asset wired into the platform —{' '}
          <strong>{videoCount ?? 0} CCTV clips</strong>, layout PNGs, JSONL, POS CSV, and Supabase.
        </p>
      </div>

      <Panel title="Store floor plan" hint="Layout PNG + zone hotspots from sample events">
        <StoreLayoutMap zoneVisits={zoneVisits} />
      </Panel>

      <div className="grid-2 sources-panels">
        <Panel title="Data sources" hint="clips · data-provided · camera mapping">
          <DataSourcesPanel />
        </Panel>
        <Panel title="Supabase persistence" hint="PostgreSQL + Realtime">
          <SupabasePanel status={supabaseStatus} />
        </Panel>
      </div>
    </>
  )
}
