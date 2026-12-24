// WMO weather codes, the numbers that describe the weather.
// Source: https://open-meteo.com/en/docs (68 is the WMO code for sleet)
// Each code has a text and a kind. The kind decides the icon and the sky colour.
const WEATHER_CODES = {
  0: ['Clear', 'clear'],
  1: ['Mostly clear', 'clear'],
  2: ['Partly cloudy', 'partly'],
  3: ['Cloudy', 'cloudy'],
  45: ['Fog', 'fog'],
  48: ['Icy fog', 'fog'],
  51: ['Light drizzle', 'drizzle'],
  53: ['Drizzle', 'drizzle'],
  55: ['Heavy drizzle', 'drizzle'],
  56: ['Freezing drizzle', 'sleet'],
  57: ['Freezing drizzle', 'sleet'],
  61: ['Light rain', 'rain'],
  63: ['Rain', 'rain'],
  65: ['Heavy rain', 'rain'],
  66: ['Freezing rain', 'sleet'],
  67: ['Freezing rain', 'sleet'],
  68: ['Sleet', 'sleet'],
  71: ['Light snow', 'snow'],
  73: ['Snow', 'snow'],
  75: ['Heavy snow', 'snow'],
  77: ['Snow grains', 'snow'],
  80: ['Light showers', 'rain'],
  81: ['Showers', 'rain'],
  82: ['Heavy showers', 'rain'],
  85: ['Snow showers', 'snow'],
  86: ['Heavy snow showers', 'snow'],
  95: ['Thunderstorm', 'storm'],
  96: ['Thunder and hail', 'storm'],
  99: ['Thunder and hail', 'storm'],
}

export function describeWeather(code) {
  const [text, kind] = WEATHER_CODES[code] || ['Unknown', 'cloudy']
  return { text, kind }
}

// "Sundsvall, Sweden", or only the name when the country is unknown.
export function placeName(place) {
  return [place.city, place.country].filter(Boolean).join(', ')
}
