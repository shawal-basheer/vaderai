import { describeWeather } from '../weatherCodes'
import WeatherIcon from './WeatherIcon'

const dayName = (date) => new Date(`${date}T00:00:00Z`).toLocaleDateString('en-GB', { weekday: 'short', timeZone: 'UTC' })

function ForecastChart({ days }) {
  return (
    <section aria-label="7 day forecast" className="shrink-0">
      <ul className="grid grid-cols-7 gap-1.5 sm:gap-3">
        {days.map((day, i) => {
          const { text } = describeWeather(day.weather_code)
          return (
            <li
              key={day.date}
              title={`${text}, ${day.precipitation.toFixed(1)} mm`}
              className={`card flex min-w-0 flex-col items-center gap-1.5 px-1 py-3 text-center ${i === 0 ? 'border-accent' : ''}`}
            >
              <span className={`text-xs font-bold ${i === 0 ? 'text-accent' : ''}`}>{i === 0 ? 'Today' : dayName(day.date)}</span>
              <WeatherIcon code={day.weather_code} className="size-6 text-accent sm:size-7" />
              <span className="sr-only">{text}</span>
              <span className="flex flex-col text-sm leading-tight sm:flex-row sm:gap-2">
                <span className="font-bold"><span className="sr-only">High </span>{Math.round(day.max)}°</span>
                <span className="text-muted"><span className="sr-only">Low </span>{Math.round(day.min)}°</span>
              </span>
              <span className="hidden text-[11px] text-muted sm:block">{day.precipitation > 0 ? `${day.precipitation.toFixed(1)} mm` : 'Dry'}</span>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

export default ForecastChart
