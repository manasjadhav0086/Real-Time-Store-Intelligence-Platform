import { Panel } from './ui/Panel'
import { KpiCard } from './ui/KpiCard'
import { CameraGrid } from './CameraGrid'
import { LiveEvents } from './LiveEvents'
import { SessionTable } from './SessionTable'
import { ShelfHeatmap } from './ShelfHeatmap'
import { QueuePanel } from './FlowAndQueue'
import { ReturningCustomers } from './ReturningCustomers'
import { PosPanel } from './PosPanel'
import { FunnelChart } from './FunnelChart'
import { BehaviorDashboard } from './behavior/BehaviorDashboard'
import type { BehaviorAnalytics, PosSummary, ProviderDashboardData, StoreManifest } from '../lib/api'
import { buildOverviewKpis, providerJsonlCount } from '../lib/overviewKpis'
import { mergeFunnel } from '../lib/zoneVisits'
import type { LiveStats } from '../hooks/useLiveData'
import type { StoreEvent, VisitorSession, QueueSnapshot } from '../lib/supabase'

type DashboardViewProps = {
  storeTitle: string
  manifest: StoreManifest | null
  provider: ProviderDashboardData | null | undefined
  behavior: BehaviorAnalytics | null
  metrics: { conversion_rate: number }
  pos: PosSummary
  funnel: Record<string, number>
  stats: LiveStats
  events: StoreEvent[]
  sessions: VisitorSession[]
  queueHistory: QueueSnapshot[]
  shelfVisits: Record<string, number>
}

export function DashboardView({
  storeTitle,
  manifest,
  provider,
  behavior,
  metrics,
  pos,
  funnel,
  stats,
  events,
  sessions,
  queueHistory,
  shelfVisits,
}: DashboardViewProps) {
  const providerPos = provider?.pos ?? pos
  const providerJsonl = provider?.jsonl
  const kpis = buildOverviewKpis(behavior, stats, metrics, providerPos)
  const funnelMerged = mergeFunnel(funnel, behavior?.journey)

  const formatRevenue = (n: number) =>
    n >= 1000 ? `₹${(n / 1000).toFixed(1)}k` : `₹${Math.round(n)}`

  const jsonlLinked = providerJsonl?.linked ?? manifest?.data_files?.events_jsonl?.exists ?? false
  const posLinked = providerPos?.linked ?? manifest?.data_files?.pos_csv?.exists ?? false
  const jsonlEventCount = providerJsonlCount(providerJsonl)
  const clipCount = manifest?.clips_inventory?.videos?.length ?? 0
  const pocSourcesOk = jsonlLinked && posLinked

  return (
    <div className="dashboard-view">
      <section id="section-overview" className="section">
        <div className="section-head">
          <h2>{storeTitle} — Store Intelligence</h2>
          <p>
            Live KPIs, cameras, analytics, POS, and events — visitor behaviour patterns at the bottom
            of the dashboard.
          </p>
        </div>

        <div className="kpi-grid">
          <KpiCard
            variant="primary"
            icon="👥"
            label="Unique visitors"
            value={kpis.unique}
            sub={`${kpis.entries} entries`}
          />
          <KpiCard icon="🚶" label="Solo" value={kpis.solo} sub={kpis.entries ? `${kpis.solo} solo` : undefined} />
          <KpiCard icon="👫" label="Groups" value={kpis.groups} variant="accent" />
          <KpiCard
            variant="success"
            icon="🛒"
            label="Entry → purchase"
            value={kpis.conversion}
            sub={kpis.purchaseCount ? `${kpis.purchaseCount} purchased` : undefined}
          />
          <KpiCard icon="⏱" label="Queue abandon" value={kpis.queueAbandon} variant="warning" />
          <KpiCard
            icon="₹"
            label="POS revenue"
            value={formatRevenue(kpis.posRevenue)}
            sub={`${kpis.posOrders} orders · CSV only`}
            variant="success"
          />
        </div>

        <div className="kpi-subsection">
          <h3 className="kpi-subsection-title">POC data sources</h3>
          <div className="kpi-grid kpi-grid-poc">
            <KpiCard
              icon="📄"
              label="JSONL events"
              value={jsonlEventCount}
              sub={jsonlLinked ? `${providerJsonl?.path ?? 'sample_events'} · not CCTV` : 'file missing'}
              variant={jsonlLinked ? 'primary' : 'warning'}
            />
            <KpiCard
              icon="📊"
              label="POS CSV"
              value={kpis.posOrders}
              sub={posLinked ? `${formatRevenue(kpis.posRevenue)} · not CCTV` : 'file missing'}
              variant={posLinked ? 'success' : 'warning'}
            />
            <KpiCard
              icon="🧪"
              label="POC files"
              value={pocSourcesOk ? 'Ready' : 'Partial'}
              sub="JSONL + POS · independent of cameras"
              variant={pocSourcesOk ? 'accent' : 'warning'}
            />
          </div>
        </div>
      </section>

      <section id="section-cameras" className="section">
        <div className="section-head">
          <h2>Live cameras</h2>
          <p>
            Three entry angles: CAM 3 - entry.mp4, entry 1.mp4, entry 2.mp4 — plus zone and billing
            clips.
          </p>
        </div>
        <Panel title="CCTV streams" flush>
          <CameraGrid />
        </Panel>
      </section>

      <section id="section-analytics" className="section">
        <div className="section-head">
          <h2>Analytics</h2>
          <p>
            Journey from entry → shelf zones (Left Shelf, Center Display, Lipstick) → billing queue.
          </p>
        </div>
        <div className="grid-2">
          <Panel title="Conversion funnel">
            <FunnelChart funnel={funnelMerged} exits={stats.exits || behavior?.visitor_kpis?.total_exits || 0} />
          </Panel>
          <Panel title="Billing queue" hint="queue_completed · queue_abandoned in JSONL">
            <QueuePanel depth={stats.queue_depth} history={queueHistory} />
          </Panel>
        </div>
        <Panel title="Zone activity" hint="Provider zones from sample_events JSONL">
          <ShelfHeatmap visits={shelfVisits} />
        </Panel>
      </section>

      <section id="section-pos" className="section">
        <div className="section-head">
          <h2>POS & revenue</h2>
          <p>
            From <code>data-provided</code> POS CSV only — not tied to live cameras or CCTV events.
          </p>
        </div>
        <Panel title="Sales summary" hint={providerPos.path ? `File: ${providerPos.path}` : 'POS CSV'}>
          <PosPanel summary={providerPos} />
        </Panel>
      </section>

      <section id="section-customers" className="section">
        <div className="section-head">
          <h2>Customers</h2>
          <p>Visitor sessions and returning customer profiles in Supabase.</p>
        </div>
        <div className="grid-2">
          <Panel title="Returning customers">
            <ReturningCustomers />
          </Panel>
          <Panel title="Visitor sessions">
            <div className="scroll-x">
              <SessionTable sessions={sessions} />
            </div>
          </Panel>
        </div>
      </section>

      <section id="section-data" className="section">
        <div className="section-head">
          <h2>Event stream</h2>
          <p>
            Live events: entry/exit, zone_entered/exited, queue_completed/abandoned — synced to
            Supabase.
          </p>
        </div>
        <Panel title="Events">
          <LiveEvents events={events} />
        </Panel>
      </section>

      <section id="section-behavior" className="section">
        <div className="section-head">
          <h2>Visitor behaviour & patterns</h2>
          <p>
            Full human journey: entry, solo vs group, zone dwell, billing queue, purchase — every
            event from JSONL + live CCTV.
          </p>
        </div>
        <Panel title="Behaviour analytics" hint={`${behavior?.total_events ?? 0} events · Supabase`}>
          <BehaviorDashboard data={behavior} />
        </Panel>
      </section>
    </div>
  )
}
