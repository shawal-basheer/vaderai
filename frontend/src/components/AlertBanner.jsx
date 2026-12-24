import { TriangleAlert } from 'lucide-react'

function AlertBanner({ alerts }) {
  if (alerts.length === 0) return null
  return (
    <div role="alert" className="flex shrink-0 flex-wrap gap-2">
      {alerts.map((alert) => (
        <div
          key={alert.type}
          className={`flex items-center gap-2 rounded-full px-3.5 py-1.5 text-xs font-semibold
            ${alert.severity === 'high' ? 'bg-red-700 text-white' : 'bg-amber-300 text-amber-950'}`}
        >
          <TriangleAlert size={15} className="shrink-0" aria-hidden="true" />
          {alert.message}
        </div>
      ))}
    </div>
  )
}

export default AlertBanner
