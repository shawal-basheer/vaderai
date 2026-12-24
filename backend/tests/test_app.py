"""
Tests run without internet: the outside services are replaced by small fakes.
Run with: pytest
"""
from datetime import date, datetime, timedelta, timezone

import groq
import httpx
import pytest
import requests
from fastapi.testclient import TestClient

import agent
import climate
import weather
from main import app

client = TestClient(app)
LAST_YEAR = datetime.now(timezone.utc).year - 1


class FakeResponse:
    def __init__(self, data, status=200):
        self.data, self.status = data, status

    def raise_for_status(self):
        if self.status >= 400:
            raise requests.HTTPError(f"status {self.status}")

    def json(self):
        return self.data


PLACES = {
    "Oslo": {"name": "Oslo", "country": "Norway", "latitude": 59.9, "longitude": 10.7, "timezone": "Europe/Oslo"},
    "Sydney": {"name": "Sydney", "country": "Australia", "latitude": -33.9, "longitude": 151.2, "timezone": "Australia/Sydney"},
    "Antarctica": {"name": "Antarctica", "latitude": -78.2, "longitude": 16.4, "timezone": "Antarctica/Syowa"},
}
PARIS = [
    {"name": "Paris", "country": "France", "admin1": "Ile-de-France", "latitude": 48.9, "longitude": 2.3, "timezone": "Europe/Paris"},
    {"name": "Paris", "country": "United States", "admin1": "Texas", "latitude": 33.7, "longitude": -95.6, "timezone": "America/Chicago"},
]


def open_meteo_forecast():
    days = [(date(2026, 1, 1) + timedelta(days=i)).isoformat() for i in range(7)]
    return {
        "current": {"temperature_2m": 5.0, "relative_humidity_2m": 99, "wind_speed_10m": 10.0,
                    "weather_code": 51, "apparent_temperature": 2.0, "uv_index": 0.5, "is_day": 0},
        "daily": {"time": days, "temperature_2m_max": [6] * 7, "temperature_2m_min": [1] * 7,
                  "weather_code": [61] * 7, "precipitation_sum": [2.0] * 7},
    }


def met_norway_forecast():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return {"properties": {"timeseries": [
        {"time": (start + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "data": {"instant": {"details": {"air_temperature": h % 24, "relative_humidity": 80.4, "wind_speed": 10}},
                  "next_1_hours": {"summary": {"symbol_code": "lightrain"}, "details": {"precipitation_amount": 0.5}}}}
        for h in range(24 * 8)
    ]}}


def archive(params):
    """Made-up history: 0.02 degrees warmer per year, 0.05 in northern winter months."""
    day, end = date.fromisoformat(params["start_date"]), date.fromisoformat(params["end_date"])
    first = day.year
    times, temps, rain = [], [], []
    while day <= end:
        cold = day.month in (12, 1, 2)
        season_year = day.year + (1 if day.month == 12 else 0)
        base = {12: 22, 1: 21, 2: 23}.get(day.month, 36)
        times.append(day.isoformat())
        temps.append(base + (season_year - first) * (0.05 if cold else 0.02))
        rain.append(1.0)
        day += timedelta(days=1)
    return {"daily": {"time": times, "temperature_2m_mean": temps, "precipitation_sum": rain}}


@pytest.fixture
def web(monkeypatch):
    """Fake internet. Set web["down"] to URLs that should fail. web["calls"] lists requests."""
    state = {"down": set(), "calls": [], "reverse": {"address": {"town": "Gavle", "country": "Sweden"}}}

    def fake_get(url, params, headers, timeout):
        state["calls"].append(url)
        if url in state["down"]:
            return FakeResponse({"error": True, "reason": "limit"}, 429)
        if url == weather.GEOCODING_URL:
            if params["name"] == "Paris":
                return FakeResponse({"results": PARIS})
            place = PLACES.get(params["name"])
            return FakeResponse({"results": [place]} if place else {})
        if url == weather.FORECAST_URL:
            return FakeResponse(open_meteo_forecast())
        if url == weather.MET_NORWAY_URL:
            return FakeResponse(met_norway_forecast())
        if url == weather.REVERSE_URL:
            return FakeResponse(state["reverse"])
        return FakeResponse(archive(params))

    monkeypatch.setattr(requests, "get", fake_get)
    return state


class FakeLLM:
    def __init__(self, reply):
        self.reply, self.messages = reply, None

    def invoke(self, messages):
        self.messages = messages
        if isinstance(self.reply, Exception):
            raise self.reply
        return type("Reply", (), {"content": self.reply})()


# ---------- Weather ----------

def test_weather_and_forecast_share_one_request(web):
    now = client.get("/weather/Oslo").json()
    assert now["temperature"] == 5.0
    assert now["is_day"] is False
    assert len(client.get("/forecast/Oslo").json()["forecast"]) == 7
    client.get("/alerts/Oslo")
    assert web["calls"].count(weather.FORECAST_URL) == 1


def test_met_norway_takes_over_when_open_meteo_refuses(web):
    web["down"].add(weather.FORECAST_URL)
    now = client.get("/weather/Oslo").json()
    assert now["source"] == "MET Norway"
    assert now["wind_speed"] == 36.0  # 10 m/s in km/h
    assert now["weather_code"] == 61
    assert now["is_day"] is True
    days = client.get("/forecast/Oslo").json()["forecast"]
    assert len(days) == 7
    assert (days[1]["max"], days[1]["min"], days[1]["precipitation"]) == (23, 0, 12.0)


def test_clear_503_with_cors_when_everything_is_down(web):
    web["down"].update({weather.FORECAST_URL, weather.MET_NORWAY_URL})
    reply = client.get("/weather/Oslo", headers={"Origin": "https://example.com"})
    assert reply.status_code == 503
    assert reply.headers["access-control-allow-origin"] == "*"


def test_a_crash_keeps_the_cors_header(monkeypatch):
    monkeypatch.setattr("main.get_current_weather", lambda *a: 1 / 0)
    reply = client.get("/weather/Oslo", headers={"Origin": "https://example.com"})
    assert reply.status_code == 500
    assert reply.headers["access-control-allow-origin"] == "*"


@pytest.mark.parametrize("path", [
    "/weather/Nowhere", "/forecast/Nowhere", "/alerts/Nowhere", "/travel/Nowhere",
    "/climate/Nowhere", "/compare?city1=Oslo&city2=Nowhere",
])
def test_unknown_city_is_404(web, path):
    reply = client.get(path)
    assert reply.status_code == 404
    assert "Nowhere" in reply.json()["detail"]


def test_place_without_country(web):
    assert client.get("/weather/Antarctica").json()["country"] == ""


def test_region_hint_picks_the_right_paris(web):
    assert weather.get_coordinates("Paris, Texas")["country"] == "United States"
    assert weather.get_coordinates("Paris, France")["country"] == "France"
    assert weather.get_coordinates("Paris")["country"] == "France"


def test_location(web):
    assert client.get("/location?lat=60.67&lon=17.14").json() == {"city": "Gavle", "country": "Sweden"}
    assert client.get("/weather/Gavle?lat=60.67&lon=17.14").json()["country"] == "Sweden"


def test_location_in_the_ocean_is_not_sundsvall(web):
    web["reverse"] = {"error": "Unable to geocode"}
    assert client.get("/location?lat=0&lon=-30").status_code == 404
    assert client.get("/location?lat=999&lon=0").status_code == 422


def test_alerts(monkeypatch):
    def alerts_for(**changes):
        now = {"city": "X", "temperature": 15, "wind_speed": 5, "humidity": 50, "weather_code": 0, "uv_index": 1}
        monkeypatch.setattr(weather, "get_current_weather", lambda *a: {**now, **changes})
        return [a["type"] for a in weather.get_weather_alerts("X")["alerts"]]

    assert alerts_for() == []
    assert alerts_for(humidity=99, temperature=2) == []  # damp winter day
    assert alerts_for(humidity=95, temperature=30) == ["humidity"]
    assert alerts_for(temperature=35) == ["heat"]
    assert alerts_for(temperature=-10) == ["cold"]
    assert alerts_for(wind_speed=50) == ["wind"]
    assert alerts_for(weather_code=95) == ["storm"]
    assert alerts_for(uv_index=9) == ["uv"]
    assert alerts_for(uv_index=None) == []


def test_compare_equal_values_say_same(web):
    result = client.get("/compare?city1=Oslo&city2=Sydney").json()["comparison"]
    assert result == {"hotter": "Same", "more_humid": "Same", "windier": "Same", "temp_difference": 0.0}


# ---------- Travel ----------

def test_best_month_is_pleasant_not_hottest(web):
    result = client.get("/travel/Oslo").json()
    assert set(result["best_months"]) == {"Dec", "Jan", "Feb"}  # 21 to 23, the rest is 36
    march = result["monthly_averages"][2]
    assert march["avg_precip"] == 31.0  # one typical month, not five added together
    assert result["best_month"] in result["reason"]


# ---------- Climate ----------

def test_climate_numbers_are_measured(web):
    result = client.get("/climate/Oslo?start_year=1970").json()
    years = LAST_YEAR - 1970
    assert result["end_year"] == LAST_YEAR
    assert result["summer_change"] == round(0.02 * years, 1)
    assert result["winter_change"] == pytest.approx(0.05 * (years - 1), abs=0.11)
    assert str(result["winter_change"]) in result["explanation"]
    assert result["image"].startswith("iVBOR")  # a PNG


def test_seasons_flip_in_the_south(web):
    result = client.get("/climate/Sydney").json()
    assert result["summer_change"] > result["winter_change"]


def test_one_unusual_year_does_not_decide_the_trend():
    steady = {y: 10.0 for y in range(1970, 2020)}
    steady[2019] = 13.0
    assert climate.fit_trend(steady)[1] < 1  # last minus first would say 3


@pytest.mark.parametrize("asked, used", [(1800, 1940), (3000, LAST_YEAR - 9)])
def test_start_year_is_kept_in_range(web, asked, used):
    assert client.get(f"/climate/Oslo?start_year={asked}").json()["start_year"] == used


FACTS = {"city": "Oslo", "start_year": 1970, "end_year": 2025, "temp_change": 1.9, "winter_change": 2.4,
         "summer_change": -0.5, "warmest_year": 2020, "coldest_year": 1985}


def test_ai_explanation_kept_only_when_numbers_match(monkeypatch):
    good = "OVERALL: Up 1.9°C since 1970.\nWINTERS: Up 2.4°C.\nSUMMERS: Down 0.5°C.\nTREND: 2020 was warmest."
    monkeypatch.setattr(agent, "get_llm", lambda: FakeLLM(good))
    assert agent.explain_climate(FACTS) == good
    monkeypatch.setattr(agent, "get_llm", lambda: FakeLLM(good.replace("2.4", "3.7")))
    assert agent.explain_climate(FACTS) == agent.plain_explanation(FACTS)
    monkeypatch.setattr(agent, "get_llm", lambda: FakeLLM(RuntimeError("down")))
    assert agent.explain_climate(FACTS) == agent.plain_explanation(FACTS)


# ---------- Chat ----------

@pytest.mark.parametrize("raw, action, data", [
    ("RESPONSE: Hi\nACTION: show_weather\nDATA: Tokyo", "show_weather", "Tokyo"),
    ("**RESPONSE:** Hi\n**ACTION:** show_weather\n**DATA:** Tokyo", "show_weather", "Tokyo"),
    ("RESPONSE: Hi\nACTION: show_compare\nDATA: London, Dubai", "show_compare", "London,Dubai"),
    ("RESPONSE: Hi\nACTION: show_compare\nDATA: London", "none", "none"),
    ("RESPONSE: Hi\nACTION: launch_rocket\nDATA: Tokyo", "none", "none"),
    ("RESPONSE: Hi\nACTION: show_weather\nDATA: None", "none", "none"),
    ("Hi", "none", "none"),
])
def test_parse_reply(raw, action, data):
    assert agent.parse_reply(raw) == {"response": "Hi", "action": action, "data": data}


@pytest.mark.parametrize("claim", [
    "Here are the weather and crowd levels for Rome.",
    "I've pulled up the monthly weather and tourist activity for Rome.",
    "I've pulled up the monthly weather and activity guide for Rome.",
])
def test_travel_answers_do_not_promise_crowds(claim):
    reply = agent.parse_reply(f"RESPONSE: {claim}\nACTION: show_travel\nDATA: Rome")
    assert reply["response"] == ("Here is the average temperature and rain for each month in Rome, "
                                 "with the best months marked. It covers weather only, not crowds or prices.")
    assert (reply["action"], reply["data"]) == ("show_travel", "Rome")


def test_correct_travel_and_other_answers_are_not_changed():
    travel = "Here is the monthly temperature and rain for Rome, with the best months marked."
    assert agent.parse_reply(f"RESPONSE: {travel}\nACTION: show_travel\nDATA: Rome")["response"] == travel
    general = "Rome gets the most tourists in summer."
    assert agent.parse_reply(f"RESPONSE: {general}\nACTION: none\nDATA: none")["response"] == general


def test_answers_with_several_lines_are_kept_whole():
    assert agent.parse_reply("RESPONSE: One\n- Two\n- Three\nACTION: none\nDATA: none")["response"] == "One\n- Two\n- Three"


def test_chat_passes_the_earlier_conversation(monkeypatch):
    llm = FakeLLM("RESPONSE: Sure\nACTION: show_climate\nDATA: Oslo")
    monkeypatch.setattr(agent, "get_llm", lambda: llm)
    reply = client.post("/chat", json={"message": "yes", "history": [
        {"role": "user", "text": "weather in Rome"},
        {"role": "ai", "text": "Want to see Oslo?", "action": "show_weather", "data": "Rome"},
    ]})
    assert reply.json()["data"] == "Oslo"
    assert [m.content for m in llm.messages[1:]] == [
        "weather in Rome",
        "RESPONSE: Want to see Oslo?\nACTION: show_weather\nDATA: Rome",
        "yes",
    ]


def test_chat_errors(monkeypatch):
    assert client.post("/chat", json={"message": ""}).status_code == 422
    assert client.post("/chat", json={"message": "hi"}).status_code == 503  # no key set

    def failing(kind, status):
        response = httpx.Response(status, request=httpx.Request("POST", "https://example.com"))
        return lambda: FakeLLM(kind("failed", response=response, body=None))

    for kind, status, expected in [(groq.NotFoundError, 404, 502), (groq.AuthenticationError, 401, 502),
                                   (groq.RateLimitError, 429, 503)]:
        monkeypatch.setattr(agent, "get_llm", failing(kind, status))
        assert client.post("/chat", json={"message": "hi"}).status_code == expected


def test_health_without_key():
    assert client.get("/health").json()["status"] == "ok"
