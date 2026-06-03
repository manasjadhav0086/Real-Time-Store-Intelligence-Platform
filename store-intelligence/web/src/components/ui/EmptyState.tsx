export function EmptyState({ message, icon = '○' }: { message: string; icon?: string }) {
  return (
    <div className="empty-state">
      <span className="empty-icon" aria-hidden>{icon}</span>
      <p>{message}</p>
    </div>
  )
}
