import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { describeWeather, placeName } from '../weatherCodes'
import WeatherIcon from './WeatherIcon'

const skyClass = (kind, isDay) => {
  if (isDay) return `sky-${kind}`
  return kind === 'clear' || kind === 'partly' ? 'sky-night' : 'sky-night-dull'
}

function HourTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const { time, temp, rain } = payload[0].payload
  return (
    <div className="card rounded-xl px-3 py-2 text-xs shadow-lg">
      <p className="font-bold">{time}</p>
      <p>{temp}°C</p>
      {rain !== null && <p>{rain}% chance of rain or snow</p>}
    </div>
  )
}

function WeatherCard({ weather, loading }) {
  if (!weather) {
    // Also shown after a failed first load, but then without the animation.
    return (
      <div role="status" aria-label={loading ? 'Loading weather' : 'No weather loaded'}
        className={`sky h-72 rounded-3xl opacity-60 fit:h-auto fit:flex-1 ${loading ? 'animate-pulse' : ''}`} />
    )
  }

  const { place, now, hours, days, source } = weather
  const { text, kind } = describeWeather(now.weather_code)

  return (
    <section
      aria-label="Current weather"
      aria-busy={loading}
      className={`flex flex-col gap-3 transition-opacity md:flex-row fit:min-h-0 fit:flex-1 ${loading ? 'opacity-60' : ''}`}
    >
      <div className={`sky ${skyClass(kind, now.is_day)} relative flex shrink-0 flex-col justify-between overflow-hidden rounded-3xl p-5 text-white md:w-64 xl:w-72`}>
        <WeatherIcon code={now.weather_code} isDay={now.is_day} className="absolute right-4 top-14 size-20 xl:size-24" strokeWidth={1.2} />
        <h1 className="font-bold leading-snug">{placeName(place)}</h1>
        <div className="mt-6">
          <p className="-ml-0.5 text-6xl font-light tracking-tighter xl:text-7xl">{Math.round(now.temperature)}°</p>
          <p className="mt-1 font-semibold">{text}</p>
          <p className="text-xs">High {Math.round(days[0].max)}°, low {Math.round(days[0].min)}°</p>
          {source !== 'Open-Meteo' && <p className="mt-1 text-xs">Backup data from {source}</p>}
        </div>
      </div>

      {hours.length > 0 && (
        <div className="card flex min-w-0 flex-1 flex-col p-4 fit:min-h-0" role="img"
          aria-label={`Temperature over the next 24 hours, from ${Math.min(...hours.map((h) => h.temp))} to ${Math.max(...hours.map((h) => h.temp))} degrees`}>
          <p className="text-xs font-semibold text-muted">Next 24 hours</p>
          {/* The chart fills the height that is left */}
          <div className="h-32 overflow-hidden fit:h-auto fit:min-h-0 fit:flex-1">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={hours} margin={{ top: 22, right: 16, left: 16, bottom: 0 }}>
                <defs>
                  <linearGradient id="hours" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="var(--accent)" stopOpacity={0.35} />
                    <stop offset="100%" stopColor="var(--accent)" stopOpacity={0} />
                  </linearGradient>
                </defs>
                {/* Some extra degrees, so small changes do not look dramatic */}
                <YAxis hide domain={['dataMin - 3', 'dataMax + 1']} />
                <XAxis dataKey="time" interval={3} axisLine={false} tickLine={false} tick={{ fill: 'var(--muted)', fontSize: 11 }} />
                <Tooltip content={<HourTooltip />} cursor={{ stroke: 'var(--accent)', strokeOpacity: 0.5 }} />
                <Area
                  type="monotone" dataKey="temp" baseValue="dataMin" stroke="var(--accent)" strokeWidth={2.5} fill="url(#hours)" isAnimationActive={false}
                  label={({ x, y, value, index }) => (index % 4 === 0
                    ? <text key={index} x={x} y={y - 10} fill="var(--ink)" fontSize={12} fontWeight={700} textAnchor="middle">{Math.round(value)}°</text>
                    : <g key={index} />)}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </section>
  )
}

export default WeatherCard
