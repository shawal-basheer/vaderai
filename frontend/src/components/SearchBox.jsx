import { useEffect, useState } from 'react'
import { Search } from 'lucide-react'
import { searchPlaces } from '../weatherApi'

function SearchBox({ onPick }) {
  const [text, setText] = useState('')
  const [found, setFound] = useState({ query: '', places: [] })
  const [active, setActive] = useState(0) // highlighted row, for the arrow keys
  const [open, setOpen] = useState(false)

  const query = text.trim()
  const ready = query.length >= 2 && found.query === query
  const places = ready ? found.places : []
  const showList = open && ready

  // Wait until the user pauses, and cancel a search that is no longer needed.
  useEffect(() => {
    if (query.length < 2) return
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        setFound({ query, places: await searchPlaces(query, controller.signal) })
        setActive(0)
      } catch {
        // Cancelled or offline: leave the list as it is
      }
    }, 250)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [query])

  const pick = (place) => {
    onPick(place)
    setText('')
    setOpen(false)
  }

  const onKeyDown = (event) => {
    if (event.key === 'Escape') setOpen(false)
    if (!showList || places.length === 0) return
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      const step = event.key === 'ArrowDown' ? 1 : -1
      setActive((active + step + places.length) % places.length)
    }
    if (event.key === 'Enter') pick(places[active])
  }

  return (
    <div className="relative w-full" onBlur={() => setOpen(false)}>
      <Search size={18} aria-hidden="true" className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-muted" />
      <input
        type="text"
        role="combobox"
        aria-label="Search for a city"
        aria-expanded={showList}
        aria-controls="place-list"
        aria-activedescendant={showList && places.length ? `place-${active}` : undefined}
        autoComplete="off"
        placeholder="Search for a city"
        value={text}
        onChange={(event) => { setText(event.target.value); setOpen(true) }}
        onFocus={() => setOpen(true)}
        onKeyDown={onKeyDown}
        className="h-10 w-full rounded-full border border-line bg-card pl-11 pr-4 text-base placeholder:text-muted sm:text-sm"
      />
      {showList && (
        <ul id="place-list" role="listbox" aria-label="Places" className="card absolute inset-x-0 top-12 z-20 overflow-hidden p-1.5 shadow-xl">
          {places.length === 0 && <li className="px-3 py-2.5 text-sm text-muted">No places found</li>}
          {places.map((place, i) => (
            <li
              key={`${place.lat},${place.lon}`}
              id={`place-${i}`}
              role="option"
              aria-selected={i === active}
              onMouseEnter={() => setActive(i)}
              onMouseDown={(event) => { event.preventDefault(); pick(place) }}
              className={`cursor-pointer rounded-2xl px-3 py-2 text-sm ${i === active ? 'bg-soft' : ''}`}
            >
              <span className="font-semibold">{place.city}</span>
              <span className="block text-xs text-muted">{[place.region, place.country].filter(Boolean).join(', ')}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export default SearchBox
