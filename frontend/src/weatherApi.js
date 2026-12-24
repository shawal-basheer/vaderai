// Loads weather straight from Open-Meteo, so the first screen does not have to
// wait for our own server to wake up. If that fails, our server is the backup.
import axios from 'axios'
import API_URL from './config'

const FORECAST_URL = 'https://api.open-meteo.com/v1/forecast'
const GEOCODING_URL = 'https://geocoding-api.open-meteo.com/v1/search'
const REVERSE_URL = 'https://nominatim.openstreetmap.org/reverse'
const TIMEOUT = 8000

// A place always looks like this: { city, region, country, lat, lon }
const toPlace = (result) => ({
  city: result.name,
  region: result.admin1 || '',
  country: result.country || '',
  lat: result.latitude,
  lon: result.longitude,
})

// Used by the search box while the user types.
export async function searchPlaces(name, signal) {
  const { data } = await axios.get(GEOCODING_URL, {
    params: { name, count: 6, language: 'en', format: 'json' },
    timeout: TIMEOUT,
    signal,
  })
  return (data.results || []).map(toPlace)
}

// Turns a name from the chat into a place. "Paris, Texas" prefers a match in Texas.
export async function findPlace(text) {
  const [name, ...rest] = text.split(',').map((part) => part.trim())
  const places = await searchPlaces(name)
  const hint = rest.at(-1)?.toLowerCase()
  const match = hint && places.find((p) => [p.region, p.country].some((n) => n.toLowerCase() === hint))
  return match || places[0] || null
}

// Turns coordinates into a place. Weather still works if the name is unknown.
export async function nameLocation(lat, lon) {
  const place = { city: 'Your location', region: '', country: '', lat, lon }
  try {
    const { data } = await axios.get(REVERSE_URL, {
      params: { lat, lon, format: 'json', zoom: 10, 'accept-language': 'en' },
      timeout: TIMEOUT,
    })
    const a = data.address || {}
    place.city = a.city || a.town || a.village || a.municipality || a.county || place.city
    place.country = a.country || ''
  } catch {
    // Keep the general name
  }
  return place
}

async function loadFromOpenMeteo(place) {
  const { data } = await axios.get(FORECAST_URL, {
    params: {
      latitude: place.lat,
      longitude: place.lon,
      current: 'temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code,apparent_temperature,uv_index,is_day',
      hourly: 'temperature_2m,precipitation_probability',
      daily: 'temperature_2m_max,temperature_2m_min,weather_code,precipitation_sum,sunrise,sunset',
      forecast_hours: 24,
      forecast_days: 7,
      timezone: 'auto',
    },
    timeout: TIMEOUT,
  })
  const { current, hourly, daily } = data
  return {
    place,
    source: 'Open-Meteo',
    now: {
      temperature: current.temperature_2m,
      feels_like: current.apparent_temperature,
      humidity: current.relative_humidity_2m,
      wind_speed: current.wind_speed_10m,
      weather_code: current.weather_code,
      uv_index: current.uv_index,
      is_day: current.is_day === 1,
      sunrise: daily.sunrise[0]?.slice(11),
      sunset: daily.sunset[0]?.slice(11),
    },
    hours: hourly.time.map((time, i) => ({
      time: time.slice(11),
      temp: hourly.temperature_2m[i],
      rain: hourly.precipitation_probability[i],
    })),
    days: daily.time.map((date, i) => ({
      date,
      max: daily.temperature_2m_max[i],
      min: daily.temperature_2m_min[i],
      weather_code: daily.weather_code[i],
      precipitation: daily.precipitation_sum[i],
    })),
  }
}

// Our server has no hourly values or sunrise, so those parts are left out.
async function loadFromServer(place) {
  const name = encodeURIComponent(place.city)
  const options = { params: { lat: place.lat, lon: place.lon } }
  const [now, forecast] = await Promise.all([
    axios.get(`${API_URL}/weather/${name}`, options),
    axios.get(`${API_URL}/forecast/${name}`, options),
  ])
  return {
    place,
    source: now.data.source,
    now: now.data,
    hours: [],
    days: forecast.data.forecast,
  }
}

export async function loadWeather(place) {
  try {
    return await loadFromOpenMeteo(place)
  } catch {
    return loadFromServer(place)
  }
}

export async function loadAlerts(place) {
  const { data } = await axios.get(`${API_URL}/alerts/${encodeURIComponent(place.city)}`, {
    params: { lat: place.lat, lon: place.lon },
  })
  return data.alerts
}
