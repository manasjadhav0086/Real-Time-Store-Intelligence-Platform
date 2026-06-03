import { ReactNode } from 'react'

type PanelProps = {
  title: string
  hint?: string
  action?: ReactNode
  children: ReactNode
  flush?: boolean
  id?: string
  className?: string
}

export function Panel({ title, hint, action, children, flush, id, className = '' }: PanelProps) {
  return (
    <section className={`panel ${className}`} id={id}>
      <header className="panel-header">
        <div className="panel-title-wrap">
          <h2 className="panel-title">{title}</h2>
          {hint && <span className="panel-hint">{hint}</span>}
        </div>
        {action}
      </header>
      <div className={`panel-body ${flush ? 'flush' : ''}`}>{children}</div>
    </section>
  )
}
