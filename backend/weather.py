"""
Current weather, forecast, alerts, city comparison and travel advice.

Open-Meteo is the main source. If it refuses a request (its free tier limits
each server address), the forecast comes from MET Norway instead.
"""
import logging
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from http_client import ServiceUnavailable, fetch_json

logger = logging.getLogger(__name__)

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
MET_NORWAY_URL = "https://api.met.no/weatherapi/locationforecast/2.0/complete"
REVERSE_URL = "https://nominatim.openstreetmap.org/reverse"

ONE_DAY = 24 * 60 * 60
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# MET Norway describes the weather in words. These are the matching WMO codes,
# which is the system Open-Meteo uses. 68 is the WMO code for sleet.
MET_SYMBOL_TO_WMO = {
    "clearsky": 0, "fair": 1, "partlycloudy": 2, "cloudy": 3, "fog": 45,
    "lightrain": 61, "rain": 63, "heavyrain": 65,
    "lightrainshowers": 80, "rainshowers": 81, "heavyrainshowers": 82,
    "lightsnow": 71, "snow": 73, "heavysnow": 75,
    "lightsnowshowers": 85, "snowshowers": 85, "heavysnowshowers": 86,
}


class CityNotFound(Exception):
    """No place matches the name or coordinates."""


# ---------- Finding places ----------

def get_coordinates(city: str) -> dict:
    """Turn a city name into a location. Also accepts "Paris, France"."""
    parts = [part.strip() for part in city.split(",") if part.strip()]
    if not parts:
        raise CityNotFound(f"City '{city}' not found")

    data = fetch_json(
        GEOCODING_URL,
        {"name": parts[0], "count": 10, "language": "en", "format": "json"},
        ttl=ONE_DAY,
    )
    results = data.get("results") or []
    if not results:
        raise CityNotFound(f"City '{city}' not found")

    # With "Paris, Texas", prefer the result whose country or region says Texas.
    best = results[0]
    if len(parts) > 1:
        hint = parts[-1].lower()
        for result in results:
            names = [result.get("country"), result.get("country_code"), result.get("admin1")]
            if hint in [name.lower() for name in names if name]:
                best = result
                break

    return {
        "city": best["name"],
        "country": best.get("country", ""),
        "latitude": best["latitude"],
        "longitude": best["longitude"],
        "timezone": best.get("timezone"),
    }


def get_city_from_coordinates(latitude: float, longitude: float) -> dict:
    """Turn coordinates into a place name, for example from the browser's location."""
    data = fetch_json(
        REVERSE_URL,
        {"lat": latitude, "lon": longitude, "format": "json",
         "zoom": 10, "accept-language": "en"},
        ttl=ONE_DAY,
    )
    address = data.get("address", {})
    for kind in ("city", "town", "village", "municipality", "county", "state"):
        if address.get(kind):
            return {
                "city": address[kind],
                "country": address.get("country", ""),
                "latitude": latitude,
                "longitude": longitude,
                "timezone": None,
            }
    raise CityNotFound("No city found at this location")


def find_location(city: str, lat: float = None, lon: float = None) -> dict:
    """Use exact coordinates when we have them, otherwise look the name up."""
    if lat is not None and lon is not None:
        return {"city": city, "country": "", "latitude": lat, "longitude": lon,
                "timezone": None, **_country_at(lat, lon)}
    return get_coordinates(city)


def _country_at(lat: float, lon: float) -> dict:
    """The country name is a nice extra, so a failure here must not stop the weather."""
    try:
        return {"country": get_city_from_coordinates(lat, lon)["country"]}
    except (ServiceUnavailable, CityNotFound):
        return {}


# ---------- Loading the weather ----------

def load_weather(location: dict) -> dict:
    """
    Current weather and 7 day forecast in one request.
    Weather, forecast, alerts and compare all share this cached answer.
    """
    try:
        return _load_open_meteo(location)
    except ServiceUnavailable as exc:
        logger.warning("Open-Meteo unavailable, using MET Norway: %s", exc)
        return _load_met_norway(location)


def _load_open_meteo(location: dict) -> dict:
    data = fetch_json(FORECAST_URL, {
        "latitude": location["latitude"],
        "longitude": location["longitude"],
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,"
                   "weather_code,apparent_temperature,uv_index,is_day",
        "daily": "temperature_2m_max,temperature_2m_min,weather_code,precipitation_sum",
        "timezone": "auto",
        "forecast_days": 7,
    })
    if "current" not in data or "daily" not in data:
        raise ServiceUnavailable("Open-Meteo sent an incomplete answer")

    current, daily = data["current"], data["daily"]
    return {
        "source": "Open-Meteo",
        "current": {
            "temperature": current["temperature_2m"],
            "feels_like": current["apparent_temperature"],
            "humidity": current["relative_humidity_2m"],
            "wind_speed": current["wind_speed_10m"],
            "weather_code": current["weather_code"],
            "uv_index": current.get("uv_index"),
            "is_day": current.get("is_day", 1) == 1,
        },
        "forecast": [
            {
                "date": day,
                "day": datetime.strptime(day, "%Y-%m-%d").strftime("%a"),
                "max": daily["temperature_2m_max"][i],
                "min": daily["temperature_2m_min"][i],
                "weather_code": daily["weather_code"][i],
                "precipitation": daily["precipitation_sum"][i],
            }
            for i, day in enumerate(daily["time"])
        ],
    }


def _met_code(block: dict):
    """Turn a symbol such as "rainshowers_day" into a WMO weather code."""
    symbol = block.get("summary", {}).get("symbol_code", "").split("_")[0]
    if not symbol:
        return None
    if "thunder" in symbol:
        return 95
    if "sleet" in symbol:
        return 68
    return MET_SYMBOL_TO_WMO.get(symbol, 3)


def _load_met_norway(location: dict) -> dict:
    # MET Norway asks for at most 4 decimals.
    data = fetch_json(MET_NORWAY_URL, {
        "lat": round(location["latitude"], 4),
        "lon": round(location["longitude"], 4),
    })
    try:
        steps = data["properties"]["timeseries"]
        now = steps[0]["data"]
        details = now["instant"]["details"]
        soon = now.get("next_1_hours") or now.get("next_6_hours") or {}
        current = {
            "temperature": details["air_temperature"],
            "feels_like": details.get("apparent_air_temperature", details["air_temperature"]),
            "humidity": round(details["relative_humidity"]),
            "wind_speed": round(details["wind_speed"] * 3.6, 1),  # m/s to km/h
            "weather_code": _met_code(soon) or 0,
            "uv_index": details.get("ultraviolet_index_clear_sky"),
            # Symbols end in _day or _night, except for weather that looks the same in both.
            "is_day": not soon.get("summary", {}).get("symbol_code", "").endswith("_night"),
        }
    except (KeyError, IndexError) as exc:
        raise ServiceUnavailable("MET Norway sent an incomplete answer") from exc

    # MET Norway gives a list of times in UTC, so group them by local day.
    # Without a known time zone, 15 degrees of longitude is about one hour.
    if location["timezone"]:
        zone = ZoneInfo(location["timezone"])
    else:
        zone = timezone(timedelta(hours=round(location["longitude"] / 15)))
    days = {}
    for step in steps:
        moment = datetime.fromisoformat(step["time"].replace("Z", "+00:00")).astimezone(zone)
        day = days.setdefault(moment.date(), {"temps": [], "codes": [], "rain": 0.0})
        day["temps"].append(step["data"]["instant"]["details"]["air_temperature"])
        # Near days come in 1 hour steps, later days in 6 hour steps.
        block = step["data"].get("next_1_hours")
        if not block:
            block = step["data"].get("next_6_hours", {})
            for limit in ("air_temperature_max", "air_temperature_min"):
                if limit in block.get("details", {}):
                    day["temps"].append(block["details"][limit])
        day["rain"] += block.get("details", {}).get("precipitation_amount", 0)
        code = _met_code(block)
        if code is not None:
            day["codes"].append(code)

    return {
        "source": "MET Norway",
        "current": current,
        "forecast": [
            {
                "date": day.isoformat(),
                "day": day.strftime("%a"),
                "max": max(values["temps"]),
                "min": min(values["temps"]),
                # Same rule as Open-Meteo: show the most severe weather of the day.
                "weather_code": max(values["codes"], default=0),
                "precipitation": round(values["rain"], 1),
            }
            for day, values in sorted(days.items())[:7]
        ],
    }


# ---------- What the API returns ----------

def get_current_weather(city: str, lat: float = None, lon: float = None) -> dict:
    location = find_location(city, lat, lon)
    weather = load_weather(location)
    return {
        "city": location["city"],
        "country": location["country"],
        **weather["current"],
        "source": weather["source"],
    }


def get_forecast(city: str, lat: float = None, lon: float = None) -> dict:
    location = find_location(city, lat, lon)
    weather = load_weather(location)
    return {
        "city": location["city"],
        "country": location["country"],
        "forecast": weather["forecast"],
        "source": weather["source"],
    }


def get_weather_alerts(city: str, lat: float = None, lon: float = None) -> dict:
    """Check the current weather for extreme conditions."""
    weather = get_current_weather(city, lat, lon)
    name = weather["city"]
    code = weather["weather_code"]
    alerts = []

    def add(kind, severity, message):
        alerts.append({"type": kind, "severity": severity, "message": message})

    if weather["temperature"] >= 35:
        add("heat", "high", f"Extreme heat in {name}: {weather['temperature']}°C")
    if weather["temperature"] <= -10:
        add("cold", "high", f"Extreme cold in {name}: {weather['temperature']}°C")
    if weather["wind_speed"] >= 50:
        add("wind", "high", f"Strong wind in {name}: {weather['wind_speed']} km/h")
    if code >= 95:
        add("storm", "high", f"Thunderstorm in {name}")
    if code in (65, 82):
        add("rain", "medium", f"Heavy rain in {name}")
    if code in (75, 86):
        add("snow", "medium", f"Heavy snow in {name}")
    if code in (56, 57, 66, 67):
        add("ice", "high", f"Freezing rain in {name}, roads may be icy")
    # Damp air is normal in cold weather. It is only a risk together with heat.
    if weather["humidity"] >= 90 and weather["temperature"] >= 27:
        add("humidity", "medium", f"Hot and very humid in {name}: {weather['humidity']}% humidity")
    if (weather["uv_index"] or 0) >= 8:
        add("uv", "medium", f"Very high UV in {name}: index {weather['uv_index']}")

    return {"city": name, "alerts": alerts}


def compare_cities(city1: str, city2: str) -> dict:
    first = get_current_weather(city1)
    second = get_current_weather(city2)

    def higher(field):
        if first[field] == second[field]:
            return "Same"
        return first["city"] if first[field] > second[field] else second["city"]

    return {
        "city1": first,
        "city2": second,
        "comparison": {
            "hotter": higher("temperature"),
            "more_humid": higher("humidity"),
            "windier": higher("wind_speed"),
            "temp_difference": round(abs(first["temperature"] - second["temperature"]), 1),
        },
    }


def _travel_score(temp: float, rain: float) -> float:
    """
    100 is ideal. Lose 4 points for each degree outside 18 to 25°C,
    and 1 point for every 5 mm of rain in the month (at most 40 points).
    """
    too_cold = max(0, 18 - temp)
    too_hot = max(0, temp - 25)
    return 100 - 4 * (too_cold + too_hot) - min(40, rain / 5)


def get_travel_advice(city: str) -> dict:
    """Average each month over the last 5 full years and pick the most pleasant ones."""
    location = get_coordinates(city)
    last_year = datetime.now(timezone.utc).year - 1
    first_year = last_year - 4

    data = fetch_json(ARCHIVE_URL, {
        "latitude": location["latitude"],
        "longitude": location["longitude"],
        "start_date": date(first_year, 1, 1).isoformat(),
        "end_date": date(last_year, 12, 31).isoformat(),
        "daily": "temperature_2m_mean,precipitation_sum",
        "timezone": "auto",
    }, ttl=ONE_DAY)
    if "daily" not in data:
        raise ServiceUnavailable("No historical data for travel advice")

    temps = {m: [] for m in range(1, 13)}
    rain = {m: [] for m in range(1, 13)}
    daily = data["daily"]
    for day, temp, wet in zip(daily["time"], daily["temperature_2m_mean"], daily["precipitation_sum"]):
        month = int(day[5:7])
        if temp is not None:
            temps[month].append(temp)
        if wet is not None:
            rain[month].append(wet)

    if not all(temps.values()) or not all(rain.values()):
        raise ServiceUnavailable("Historical data for travel advice is incomplete")

    years = last_year - first_year + 1
    monthly = []
    for m in range(1, 13):
        monthly.append({
            "month": MONTHS[m - 1],
            "avg_temp": round(sum(temps[m]) / len(temps[m]), 1),
            "avg_precip": round(sum(rain[m]) / years, 1),  # mm in a typical month
        })

    ranked = sorted(monthly, key=lambda m: _travel_score(m["avg_temp"], m["avg_precip"]), reverse=True)
    best = ranked[0]
    return {
        "city": location["city"],
        "country": location["country"],
        "monthly_averages": monthly,
        "best_month": best["month"],
        "best_months": [m["month"] for m in ranked[:3]],
        "reason": (
            f"{best['month']} averages {best['avg_temp']}°C with {best['avg_precip']} mm of rain, "
            f"the closest match to mild and dry weather. "
            f"Next best: {ranked[1]['month']} and {ranked[2]['month']}. "
            f"Based on {first_year} to {last_year}."
        ),
    }
