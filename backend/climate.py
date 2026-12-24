"""
Historical temperature: real yearly and seasonal changes, plus the Matplotlib chart.
"""
import base64
import io
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")  # draw to memory, the server has no screen
from matplotlib.figure import Figure

from http_client import ServiceUnavailable, fetch_json
from weather import ARCHIVE_URL, ONE_DAY, get_coordinates

FIRST_YEAR = 1940   # the archive starts here
MIN_YEARS = 10      # a shorter period says more about weather than climate
NORTH_WINTER = (12, 1, 2)
NORTH_SUMMER = (6, 7, 8)


def average(values):
    return sum(values) / len(values)


def fit_trend(yearly: dict):
    """
    Least squares line through {year: temperature}.
    Returns the line's value for each year, and the total change along it.
    Using the line means one unusual year cannot decide the result.
    """
    years = sorted(yearly)
    mean_year = average(years)
    mean_temp = average(yearly.values())
    slope = (
        sum((y - mean_year) * (yearly[y] - mean_temp) for y in years)
        / sum((y - mean_year) ** 2 for y in years)
    )
    line = [mean_temp + slope * (y - mean_year) for y in years]
    return line, round(line[-1] - line[0], 1)


def season_averages(dates, temps, months, start_year):
    """
    Average temperature of one season per year.
    December belongs to the winter that ends the next year.
    """
    groups = {}
    for day, temp in zip(dates, temps):
        year, month = int(day[:4]), int(day[5:7])
        if temp is None or month not in months:
            continue
        if month == 12:
            year += 1
        groups.setdefault(year, []).append(temp)
    # A full season has about 90 days, so this drops the cut-off ones at each end.
    return {y: average(v) for y, v in groups.items() if y >= start_year and len(v) >= 85}


def draw_chart(title, yearly, line, change, start_year):
    years = sorted(yearly)
    # Figure is used directly because pyplot is not safe with parallel requests.
    fig = Figure(figsize=(12, 5), facecolor="#1f2937")
    ax = fig.subplots()
    ax.set_facecolor("#1f2937")
    ax.plot(years, [yearly[y] for y in years], color="#60a5fa", marker="o",
            markersize=4, linewidth=1.2, label="Yearly average")
    ax.plot(years, line, color="#f87171", linewidth=2.5,
            label=f"Trend ({change:+.1f}°C since {start_year})")
    ax.set_title(title, color="white", fontsize=14, pad=15)
    ax.set_xlabel("Year", color="#d1d5db", fontsize=12)
    ax.set_ylabel("Average temperature (°C)", color="#d1d5db", fontsize=12)
    ax.tick_params(colors="#d1d5db")
    for side in ax.spines.values():
        side.set_color("#374151")
    ax.legend(facecolor="#374151", labelcolor="white", fontsize=11)
    ax.grid(axis="y", color="#374151", alpha=0.6)

    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=100, bbox_inches="tight")
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def get_historical_climate(city: str, start_year: int = 1970) -> dict:
    location = get_coordinates(city)
    last_year = datetime.now(timezone.utc).year - 1  # the last full year
    start_year = max(FIRST_YEAR, min(start_year, last_year - MIN_YEARS + 1))

    data = fetch_json(ARCHIVE_URL, {
        "latitude": location["latitude"],
        "longitude": location["longitude"],
        "start_date": f"{start_year}-01-01",
        "end_date": f"{last_year}-12-31",
        "daily": "temperature_2m_mean",
        "timezone": "auto",
    }, ttl=ONE_DAY)
    if "daily" not in data:
        raise ServiceUnavailable("No historical climate data")

    dates = data["daily"]["time"]
    temps = data["daily"]["temperature_2m_mean"]

    by_year = {}
    for day, temp in zip(dates, temps):
        if temp is not None:
            by_year.setdefault(int(day[:4]), []).append(temp)
    yearly = {y: average(v) for y, v in by_year.items() if len(v) >= 350}
    if len(yearly) < 2:
        raise ServiceUnavailable("Not enough historical climate data")

    # The seasons are the other way round south of the equator.
    if location["latitude"] >= 0:
        winter_months, summer_months = NORTH_WINTER, NORTH_SUMMER
    else:
        winter_months, summer_months = NORTH_SUMMER, NORTH_WINTER

    line, change = fit_trend(yearly)
    winters = season_averages(dates, temps, winter_months, start_year)
    summers = season_averages(dates, temps, summer_months, start_year)
    winter_change = fit_trend(winters)[1] if len(winters) > 1 else None
    summer_change = fit_trend(summers)[1] if len(summers) > 1 else None
    end_year = max(yearly)

    title = f"Historical Temperature: {location['city']}, {location['country']} ({start_year} to {end_year})"
    return {
        "city": location["city"],
        "country": location["country"],
        "start_year": start_year,
        "end_year": end_year,
        "temp_change": change,
        "winter_change": winter_change,
        "summer_change": summer_change,
        "warmest_year": max(yearly, key=yearly.get),
        "coldest_year": min(yearly, key=yearly.get),
        "image": draw_chart(title, yearly, line, change, start_year),
    }
