import {
  Cloud, CloudDrizzle, CloudFog, CloudHail, CloudLightning, CloudMoon, CloudRain, CloudSnow, CloudSun, Moon, Sun,
} from 'lucide-react'
import { describeWeather } from '../weatherCodes'

const DAY_ICONS = {
  clear: Sun, partly: CloudSun, cloudy: Cloud, fog: CloudFog, drizzle: CloudDrizzle,
  rain: CloudRain, sleet: CloudHail, snow: CloudSnow, storm: CloudLightning,
}
const NIGHT_ICONS = { ...DAY_ICONS, clear: Moon, partly: CloudMoon }

function WeatherIcon({ code, isDay = true, ...props }) {
  const Icon = (isDay ? DAY_ICONS : NIGHT_ICONS)[describeWeather(code).kind]
  return <Icon aria-hidden="true" strokeWidth={1.6} {...props} />
}

export default WeatherIcon
