import type { SupabaseStatus } from '../../hooks/useDashboard'

type HeaderProps = {
  storeId: string
  wsConnected: boolean
  supabase: SupabaseStatus | null
  realtimeEnabled: boolean
}

export function Header({ storeId, wsConnected, supabase, realtimeEnabled }: HeaderProps) {
  const sbOk = supabase?.connected === true

  return (
    <header className="topbar">
      <div className="topbar-left">
        <h1 className="page-title">Operations dashboard</h1>
        <span className="store-chip">{storeId}</span>
      </div>

      <div className="topbar-status">
        <StatusPill
          label="WebSocket"
          ok={wsConnected}
          detail={wsConnected ? 'Streaming' : 'Reconnecting'}
        />
        <StatusPill
          label="Supabase"
          ok={sbOk}
          detail={
            !supabase?.configured
              ? 'Not configured'
              : sbOk
                ? 'Connected'
                : supabase?.error ?? 'Offline'
          }
        />
        <StatusPill
          label="Realtime"
          ok={realtimeEnabled && sbOk}
          detail={realtimeEnabled ? 'Browser channel' : 'API proxy only'}
        />
        <div className={`live-pill ${wsConnected ? 'on' : ''}`}>
          <span className="pulse" />
          {wsConnected ? 'Live' : 'Offline'}
        </div>
      </div>
    </header>
  )
}

function StatusPill({ label, ok, detail }: { label: string; ok: boolean; detail: string }) {
  return (
    <div className={`status-pill ${ok ? 'ok' : 'warn'}`} title={detail}>
      <span className="status-dot" />
      <span className="status-label">{label}</span>
    </div>
  )
}
