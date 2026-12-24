import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { placeName } from '../weatherCodes'
import CardHeader from './CardHeader'

function MonthTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const { month, avg_temp, avg_precip } = payload[0].payload
  return (
    <div className="card rounded-xl px-3 py-2 text-xs shadow-lg">
      <p className="font-bold">{month}</p>
      <p>{avg_temp}°C on average</p>
      <p>{avg_precip} mm of rain</p>
    </div>
  )
}

function TravelCard({ data, onClose }) {
  const isBest = (month) => data.best_months.includes(month)
  return (
    <>
      <CardHeader title={`Best time to visit ${data.city}`} subtitle={placeName(data)} onClose={onClose} />
      <div className="mb-2 flex shrink-0 flex-wrap gap-2">
        {data.best_months.map((month, i) => (
          <span key={month} className={`rounded-full px-3.5 py-1 text-xs font-bold ${i === 0 ? 'bg-good text-card' : 'bg-soft text-good'}`}>
            {month}
          </span>
        ))}
      </div>
      <p className="mb-3 shrink-0 text-xs leading-relaxed">{data.reason}</p>

      <p className="mb-1 shrink-0 text-xs font-semibold text-muted">Average temperature (°C), best months in green</p>
      <div className="h-44 overflow-hidden fit:h-auto fit:min-h-24 fit:flex-1">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data.monthly_averages} margin={{ top: 5, right: 0, left: -28, bottom: 0 }}>
          <XAxis dataKey="month" interval={0} axisLine={false} tickLine={false} tick={{ fill: 'var(--muted)', fontSize: 11 }} />
          <YAxis axisLine={false} tickLine={false} tick={{ fill: 'var(--muted)', fontSize: 11 }} />
          <Tooltip content={<MonthTooltip />} cursor={{ fill: 'var(--soft)' }} />
          <Bar dataKey="avg_temp" radius={6} maxBarSize={36} isAnimationActive={false}>
            {data.monthly_averages.map((m) => (
              <Cell key={m.month} fill={isBest(m.month) ? 'var(--good)' : 'var(--accent)'} fillOpacity={isBest(m.month) ? 1 : 0.35} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
      </div>

      <ul className="mt-3 grid shrink-0 grid-cols-4 gap-1.5 text-[11px] sm:grid-cols-6 xl:grid-cols-12">
        {data.monthly_averages.map((m) => (
          <li key={m.month} className="rounded-xl bg-soft px-2 py-1.5">
            <span className={`font-bold ${isBest(m.month) ? 'text-good' : ''}`}>{m.month}</span>
            <span className="block">{m.avg_temp}°C</span>
            <span className="block text-muted">{Math.round(m.avg_precip)} mm</span>
          </li>
        ))}
      </ul>
    </>
  )
}

export default TravelCard
