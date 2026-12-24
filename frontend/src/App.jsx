import { useCallback, useEffect, useRef, useState } from 'react'
import axios from 'axios'
import { CircleAlert, X } from 'lucide-react'
import API_URL from './config'
import { findPlace, loadAlerts, loadWeather, nameLocation } from './weatherApi'
import Navbar from './components/Navbar'
import WeatherCard from './components/WeatherCard'
import ForecastChart from './components/ForecastChart'
import DetailsGrid from './components/DetailsGrid'
import AlertBanner from './components/AlertBanner'
import CompareCard from './components/CompareCard'
import TravelCard from './components/TravelCard'
import ClimateChart from './components/ClimateChart'
import ChatBox from './components/ChatBox'

const DEFAULT_PLACE = { city: 'Sundsvall', region: '', country: 'Sweden', lat: 62.39, lon: 17.31 }
const PLACE_KEY = 'vaderai.place'
const THEME_KEY = 'vaderai.theme'
const CARDS = { compare: CompareCard, travel: TravelCard, climate: ClimateChart }

// Storage can be blocked by the browser. The app then simply forgets between visits.
const readStorage = (key) => {
  try { return JSON.parse(localStorage.getItem(key)) } catch { return null }
}
const writeStorage = (key, value) => {
  try { localStorage.setItem(key, JSON.stringify(value)) } catch { /* not important */ }
}

// Our server explains most problems itself, in "detail".
const errorText = (error) => {
  const detail = error.response?.data?.detail
  return typeof detail === 'string' ? detail : 'Could not load the data. Check your connection and try again.'
}

function App() {
  const [theme, setTheme] = useState(() =>
    readStorage(THEME_KEY) || (window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'))
  const [weather, setWeather] = useState(null)
  const [alerts, setAlerts] = useState([])
  const [loading, setLoading] = useState(true)
  const [locating, setLocating] = useState(false)
  const [card, setCard] = useState(null) // { type: 'compare' | 'travel' | 'climate', data }
  const [cardLoading, setCardLoading] = useState(false)
  const [error, setError] = useState('')

  // Each request gets a number. An answer is ignored if a newer request has started.
  const weatherRequest = useRef(0)
  const cardRequest = useRef(0)
  const topRef = useRef(null)

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    writeStorage(THEME_KEY, theme)
  }, [theme])

  useEffect(() => {
    document.title = weather ? `${weather.place.city} - VäderAI` : 'VäderAI - Weather Intelligence'
  }, [weather])

  // getPlace may be a place, or a function that looks one up.
  const showWeather = useCallback(async (getPlace) => {
    const id = ++weatherRequest.current
    const isCurrent = () => id === weatherRequest.current
    setLoading(true)
    setError('')
    try {
      const place = typeof getPlace === 'function' ? await getPlace() : getPlace
      const result = await loadWeather(place)
      if (!isCurrent()) return
      setWeather(result)
      setAlerts([])
      // Alerts come from our server and may be slow, so nothing waits for them.
      loadAlerts(place).then((list) => { if (isCurrent()) setAlerts(list) }).catch(() => {})
    } catch (err) {
      if (isCurrent()) setError(err.notFound || errorText(err))
    } finally {
      if (isCurrent()) setLoading(false)
    }
  }, [])

  const showCity = (name) => showWeather(async () => {
    const place = await findPlace(name)
    if (!place) throw { notFound: `Could not find a place called "${name}".` }
    return place
  })

  // Runs in the background. The weather on screen stays until the location is known.
  const locate = useCallback((askedByUser) => {
    const startedAt = weatherRequest.current
    if (!navigator.geolocation) {
      if (askedByUser) setError('This browser cannot share your location. Search for your city instead.')
      return
    }
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      async ({ coords }) => {
        // Two decimals is about 1 km: enough for weather, and better for privacy.
        const lat = Number(coords.latitude.toFixed(2))
        const lon = Number(coords.longitude.toFixed(2))
        const place = await nameLocation(lat, lon)
        writeStorage(PLACE_KEY, place)
        setLocating(false)
        // Do not replace a city the user picked in the meantime.
        if (askedByUser || startedAt === weatherRequest.current) showWeather(place)
      },
      () => {
        setLocating(false)
        if (askedByUser) setError('Could not get your location. Allow location access, or search for your city.')
      },
      // A rough position up to an hour old is fine for weather, and much faster than GPS.
      { enableHighAccuracy: false, maximumAge: 60 * 60 * 1000, timeout: 10000 },
    )
  }, [showWeather])

  // First visit: show weather at once, then switch to the real location when we have it.
  useEffect(() => {
    const start = setTimeout(() => {
      showWeather(readStorage(PLACE_KEY) || DEFAULT_PLACE)
      locate(false)
    }, 0)
    return () => clearTimeout(start)
  }, [showWeather, locate])

  const showCard = async (type, path, params) => {
    const id = ++cardRequest.current
    setCardLoading(true)
    setError('')
    // On phones the result is above the chat, so bring it into view.
    setTimeout(() => topRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50)
    try {
      const { data } = await axios.get(`${API_URL}${path}`, { params })
      if (id === cardRequest.current) setCard({ type, data })
    } catch (err) {
      if (id === cardRequest.current) setError(errorText(err))
    } finally {
      if (id === cardRequest.current) setCardLoading(false)
    }
  }

  const closeCard = () => {
    cardRequest.current++
    setCard(null)
    setCardLoading(false)
  }

  const CardContent = card && CARDS[card.type]

  return (
    <div className="mx-auto flex max-w-[1600px] flex-col gap-3 px-4 pb-2 fit:h-dvh fit:overflow-hidden">
      <Navbar
        theme={theme}
        onToggleTheme={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
        onPick={(place) => { closeCard(); showWeather(place) }}
        onLocate={() => { closeCard(); locate(true) }}
        locating={locating}
      />

      {/* Floats above the page, so it does not push anything down */}
      {error && (
        <div role="alert" className="card fixed inset-x-4 top-4 z-30 mx-auto flex max-w-lg items-center gap-3 py-2 pl-4 pr-2 text-sm shadow-xl">
          <CircleAlert size={18} className="shrink-0 text-warm" aria-hidden="true" />
          <span className="flex-1">{error}</span>
          <button onClick={() => setError('')} aria-label="Close message" className="rounded-full p-2 hover:bg-soft"><X size={16} /></button>
        </div>
      )}

      <main className="flex flex-col gap-3 fit:grid fit:min-h-0 fit:flex-1 fit:grid-cols-[minmax(0,1fr)_320px] xl:fit:grid-cols-[minmax(0,1fr)_360px]">
        <div ref={topRef} className="flex min-w-0 scroll-mt-3 flex-col gap-3 fit:min-h-0">
          {card || cardLoading ? (
            // A result from the chat takes the place of the weather until it is closed.
            <section className="card flex flex-1 flex-col p-4 fit:min-h-0 fit:overflow-y-auto">
              {cardLoading
                ? <p role="status" className="m-auto animate-pulse py-10 text-sm text-muted">Collecting the data...</p>
                : <CardContent data={card.data} onClose={closeCard} />}
            </section>
          ) : (
            <>
              <AlertBanner alerts={alerts} />
              <WeatherCard weather={weather} loading={loading} />
              {weather && <DetailsGrid now={weather.now} />}
              {weather && <ForecastChart days={weather.days} />}
            </>
          )}
        </div>

        <div className="h-[460px] fit:h-auto fit:min-h-0">
          <ChatBox
            onWeather={(city) => { closeCard(); showCity(city) }}
            onCompare={(city1, city2) => showCard('compare', '/compare', { city1, city2 })}
            onTravel={(city) => showCard('travel', `/travel/${encodeURIComponent(city)}`)}
            onClimate={(city, year) => showCard('climate', `/climate/${encodeURIComponent(city)}`, { start_year: year })}
          />
        </div>
      </main>

      <footer className="text-[11px] text-muted">
        Weather data: Open-Meteo and MET Norway (CC BY 4.0). Place names: © OpenStreetMap contributors.
      </footer>
    </div>
  )
}

export default App
