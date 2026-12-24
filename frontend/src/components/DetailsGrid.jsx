import { Droplets, Sunrise, Sunset, SunMedium, Thermometer, Wind } from 'lucide-react'

// Levels from the World Health Organization's UV index
const uvLevel = (uv) => {
  if (uv < 3) return 'Low'
  if (uv < 6) return 'Moderate'
  if (uv < 8) return 'High'
  if (uv < 11) return 'Very high'
  return 'Extreme'
}

function DetailsGrid({ now }) {
  const details = [
    [Thermometer, 'Feels like', `${now.feels_like}°C`],
    [Droplets, 'Humidity', `${now.humidity}%`],
    [Wind, 'Wind', `${now.wind_speed} km/h`],
    typeof now.uv_index === 'number' && [SunMedium, 'UV index', `${Math.round(now.uv_index)} ${uvLevel(now.uv_index)}`],
    now.sunrise && [Sunrise, 'Sunrise', now.sunrise],
    now.sunset && [Sunset, 'Sunset', now.sunset],
  ].filter(Boolean)

  return (
    <section aria-label="Details" className="grid shrink-0 grid-cols-3 gap-1.5 sm:gap-3 md:grid-flow-col md:auto-cols-fr md:grid-cols-none">
      {details.map(([Icon, label, value]) => (
        <div key={label} className="card min-w-0 px-3 py-2.5">
          <p className="flex items-center gap-1.5 text-[11px] font-semibold text-muted">
            <Icon size={14} aria-hidden="true" /> {label}
          </p>
          <p className="mt-0.5 text-sm font-bold">{value}</p>
        </div>
      ))}
    </section>
  )
}

export default DetailsGrid
