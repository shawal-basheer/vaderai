"""
The VäderAI web API. Each function below is one address the frontend can call.
"""
import logging
from typing import Literal

import groq
from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from agent import AgentNotConfigured, ask_agent, explain_climate, model_name
from climate import get_historical_climate
from http_client import ServiceUnavailable
from weather import (
    CityNotFound,
    compare_cities,
    get_city_from_coordinates,
    get_current_weather,
    get_forecast,
    get_travel_advice,
    get_weather_alerts,
)

logger = logging.getLogger(__name__)

app = FastAPI(
    title="VäderAI",
    description="AI Powered Weather Intelligence Agent",
    version="2.0.0",
)


# ---------- Errors ----------

@app.middleware("http")
async def catch_unexpected_errors(request: Request, call_next):
    """
    Turns any crash into a normal 500 answer. This is added before the CORS
    middleware, so CORS wraps it and the browser can read the real error.
    """
    try:
        return await call_next(request)
    except Exception:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(CityNotFound)
def city_not_found(request: Request, exc: CityNotFound):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(ServiceUnavailable)
def service_unavailable(request: Request, exc: ServiceUnavailable):
    logger.error("%s: %s", request.url.path, exc)
    return JSONResponse(
        status_code=503,
        content={"detail": "The weather service is not responding. Please try again in a moment."},
    )


@app.exception_handler(AgentNotConfigured)
def agent_not_configured(request: Request, exc: AgentNotConfigured):
    return JSONResponse(status_code=503, content={"detail": "The AI chat is not configured."})


@app.exception_handler(groq.GroqError)
def groq_failed(request: Request, exc: groq.GroqError):
    logger.error("Groq error: %s", exc)
    if isinstance(exc, groq.NotFoundError):
        return JSONResponse(status_code=502, content={"detail": "Configured Groq model was not found."})
    if isinstance(exc, (groq.AuthenticationError, groq.PermissionDeniedError)):
        return JSONResponse(status_code=502, content={"detail": "Groq authentication failed."})
    if isinstance(exc, groq.RateLimitError):
        return JSONResponse(status_code=503, content={"detail": "The AI is busy. Please try again in a minute."})
    return JSONResponse(status_code=502, content={"detail": "The AI service is not responding."})


# ---------- What the chat accepts ----------

class ChatMessage(BaseModel):
    role: Literal["user", "ai"]
    text: str = Field(max_length=4000)
    # Only used for AI messages: the card that was opened with the answer.
    action: Literal["show_weather", "show_travel", "show_compare", "show_climate", "none"] = "none"
    data: str = Field(default="none", max_length=200)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    history: list[ChatMessage] = Field(default=[], max_length=10)


Latitude = Query(default=None, ge=-90, le=90)
Longitude = Query(default=None, ge=-180, le=180)


# ---------- Addresses ----------

@app.get("/")
def home():
    return {"message": "Welcome to VäderAI!", "status": "running"}


@app.get("/health")
def health():
    return {"status": "ok", "groq_model": model_name()}


@app.get("/weather/{city}")
def weather(city: str, lat: float | None = Latitude, lon: float | None = Longitude):
    return get_current_weather(city, lat, lon)


@app.get("/forecast/{city}")
def forecast(city: str, lat: float | None = Latitude, lon: float | None = Longitude):
    return get_forecast(city, lat, lon)


@app.get("/alerts/{city}")
def alerts(city: str, lat: float | None = Latitude, lon: float | None = Longitude):
    return get_weather_alerts(city, lat, lon)


@app.get("/location")
def location(lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180)):
    place = get_city_from_coordinates(lat, lon)
    return {"city": place["city"], "country": place["country"]}


@app.get("/compare")
def compare(city1: str, city2: str):
    return compare_cities(city1, city2)


@app.get("/travel/{city}")
def travel(city: str):
    return get_travel_advice(city)


@app.get("/climate/{city}")
def climate(city: str, start_year: int = 1970):
    result = get_historical_climate(city, start_year)
    result["explanation"] = explain_climate(result)
    return result


@app.post("/chat")
def chat(request: ChatRequest):
    history = [message.model_dump() for message in request.history]
    return ask_agent(request.message, history)
