import { X } from 'lucide-react'

// The top of the compare, travel and climate cards.
function CardHeader({ title, subtitle, onClose }) {
  return (
    <div className="mb-3 flex shrink-0 items-start justify-between gap-3">
      <div>
        <h2 className="font-bold">{title}</h2>
        <p className="text-xs text-muted">{subtitle}</p>
      </div>
      <button onClick={onClose} aria-label="Close card" className="rounded-full p-2 hover:bg-soft"><X size={18} /></button>
    </div>
  )
}

export default CardHeader
