import { describeWeather } from '../weatherCodes'
import CardHeader from './CardHeader'
import WeatherIcon from './WeatherIcon'

function City({ city }) {
  return (
    <div className="flex min-w-0 flex-col justify-center rounded-2xl bg-soft p-4">
      <h3 className="font-bold">{city.city}</h3>
      <p className="text-xs text-muted">{city.country}</p>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
        <p className="text-4xl font-light tracking-tight sm:text-5xl">{Math.round(city.temperature)}°</p>
        <WeatherIcon code={city.weather_code} isDay={city.is_day} size={40} className="text-accent" />
      </div>
      <p className="mt-1 text-sm">{describeWeather(city.weather_code).text}</p>
    </div>
  )
}

function CompareCard({ data, onClose }) {
  const { city1, city2, comparison } = data
  const rows = [
    ['Temperature', 'temperature', '°C', comparison.hotter],
    ['Feels like', 'feels_like', '°C'],
    ['Humidity', 'humidity', '%', comparison.more_humid],
    ['Wind', 'wind_speed', ' km/h', comparison.windier],
  ]
  const summary = comparison.hotter === 'Same'
    ? 'Both cities have the same temperature right now'
    : `${comparison.hotter} is ${comparison.temp_difference}°C warmer right now`

  return (
    <>
      <CardHeader title={`${city1.city} and ${city2.city}`} subtitle={summary} onClose={onClose} />
      <div className="grid flex-1 grid-cols-2 gap-3">
        <City city={city1} />
        <City city={city2} />
      </div>
      <table className="mt-2 w-full shrink-0 table-fixed text-sm">
        <thead className="sr-only">
          <tr><th>{city1.city}</th><th>Measure</th><th>{city2.city}</th></tr>
        </thead>
        <tbody>
          {rows.map(([label, field, unit, winner]) => (
            <tr key={field} className="border-b border-line last:border-0">
              <td className={`py-2.5 pl-4 ${winner === city1.city ? 'font-bold' : ''}`}>{city1[field]}{unit}</td>
              <th scope="row" className="text-xs font-semibold text-muted">{label}</th>
              <td className={`py-2.5 pr-4 text-right ${winner === city2.city ? 'font-bold' : ''}`}>{city2[field]}{unit}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  )
}

export default CompareCard
