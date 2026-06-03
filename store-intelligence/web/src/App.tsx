import { useEffect, useState, useCallback } from 'react'
import { Sidebar, DASHBOARD_SECTIONS, type AppView, type DashboardSectionId } from './components/layout/Sidebar'
import { Header } from './components/layout/Header'
import { DashboardView } from './components/DashboardView'
import { StorePlanSourcesSection } from './components/StorePlanSourcesSection'
import { useLiveData } from './hooks/useLiveData'
import { useDashboard } from './hooks/useDashboard'
import { fetchManifest, type StoreManifest } from './lib/api'
import { mergeZoneVisits } from './lib/zoneVisits'
import { supabase } from './lib/supabase'

const STORE_ID = 'ST1008'

export default function App() {
  const [view, setView] = useState<AppView>('dashboard')
  const [activeSection, setActiveSection] = useState<DashboardSectionId>('overview')
  const [manifest, setManifest] = useState<StoreManifest | null>(null)
  const { events, sessions, stats, queueHistory, shelfVisits, connected } = useLiveData()
  const { data: dash, status: sbStatus } = useDashboard(STORE_ID)

  const metrics = dash.analytics.metrics
  const funnel = dash.analytics.funnel
  const zoneVisits = mergeZoneVisits(dash.analytics.zone_visits, shelfVisits)
  const pos = dash.provider?.pos ?? dash.pos
  const provider = dash.provider
  const behavior = dash.behavior ?? null

  const goToSection = useCallback((id: DashboardSectionId) => {
    setView('dashboard')
    setActiveSection(id)
    requestAnimationFrame(() => {
      document.getElementById(`section-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    })
  }, [])

  const onViewChange = useCallback((next: AppView) => {
    setView(next)
    if (next === 'dashboard') {
      requestAnimationFrame(() => {
        document.getElementById(`section-${activeSection}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      })
    } else {
      window.scrollTo({ top: 0, behavior: 'smooth' })
    }
  }, [activeSection])

  useEffect(() => {
    fetchManifest().then(setManifest).catch(console.error)
  }, [])

  useEffect(() => {
    if (view !== 'dashboard') return

    const observer = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (e.isIntersecting) {
            const id = e.target.id.replace('section-', '') as DashboardSectionId
            if (DASHBOARD_SECTIONS.includes(id)) setActiveSection(id)
          }
        }
      },
      { rootMargin: '-20% 0px -60% 0px', threshold: 0 }
    )

    DASHBOARD_SECTIONS.forEach((id) => {
      const el = document.getElementById(`section-${id}`)
      if (el) observer.observe(el)
    })
    return () => observer.disconnect()
  }, [view])

  const storeTitle = manifest?.store_name ?? 'Brigade Road'
  const videoCount = manifest?.clips_inventory?.videos?.length ?? 0

  return (
    <div className="shell">
      <Sidebar
        view={view}
        activeSection={activeSection}
        onViewChange={onViewChange}
        onSectionChange={goToSection}
        storeName={storeTitle}
      />

      <div className="shell-main">
        <Header
          storeId={STORE_ID}
          wsConnected={connected}
          supabase={sbStatus}
          realtimeEnabled={!!supabase}
        />

        <div className="content">
          {view === 'dashboard' ? (
            <DashboardView
              storeTitle={storeTitle}
              manifest={manifest}
              provider={provider}
              behavior={behavior}
              metrics={metrics}
              pos={pos}
              funnel={funnel}
              stats={stats}
              events={events}
              sessions={sessions}
              queueHistory={queueHistory}
              shelfVisits={zoneVisits}
            />
          ) : (
            <div className="sources-view">
              <StorePlanSourcesSection
                zoneVisits={shelfVisits}
                supabaseStatus={sbStatus}
                storeName={storeTitle}
                videoCount={videoCount}
              />
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
