import { placeName } from '../weatherCodes'
import CardHeader from './CardHeader'

const signed = (value) => {
  if (value === null) return 'n/a'
  return `${value > 0 ? '+' : ''}${value.toFixed(1)}°C`
}
const tone = (value) => (value > 0 ? 'text-warm' : 'text-accent')

function ClimateChart({ data, onClose }) {
  const { city, start_year, end_year, temp_change, winter_change, summer_change, explanation, image } = data

  // The explanation has one line per section, such as "WINTERS: Winters have ..."
  const lines = explanation.split('\n')
  const textFor = (label) => lines.find((line) => line.startsWith(`${label}:`))?.slice(label.length + 1).trim()

  const changes = [
    ['Whole year', temp_change, textFor('OVERALL')],
    ['Winters', winter_change, textFor('WINTERS')],
    ['Summers', summer_change, textFor('SUMMERS')],
  ]

  return (
    <>
      <CardHeader title={`How ${city} has changed`} subtitle={`${placeName(data)}, ${start_year} to ${end_year}`} onClose={onClose} />
      <div className="grid shrink-0 gap-2 sm:grid-cols-3">
        {changes.map(([label, value, text]) => (
          <div key={label} className="rounded-2xl bg-soft px-4 py-3">
            <h3 className="text-xs font-semibold text-muted">{label}</h3>
            <p className={`text-xl font-bold ${tone(value)}`}>{signed(value)}</p>
            <p className="mt-1 text-xs leading-relaxed">{text}</p>
          </div>
        ))}
      </div>
      <p className="my-2.5 shrink-0 text-xs leading-relaxed">{textFor('TREND')}</p>
      <img
        src={`data:image/png;base64,${image}`}
        alt={`Yearly average temperature in ${city} from ${start_year} to ${end_year}. Trend: ${signed(temp_change)}.`}
        className="h-auto w-full rounded-2xl bg-[#1f2937] object-contain fit:min-h-0 fit:flex-1"
      />
    </>
  )
}

export default ClimateChart
