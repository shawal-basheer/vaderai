# VäderAI 🌤️

An AI-powered global weather intelligence agent built with React and FastAPI.

## Live Demo

🔗 [vader-ai.vercel.app](https://vader-ai.vercel.app)

## Features

- Real-time global weather for any city
- 7 day forecast with icons and rain, based on the real weather code of each day
- Historical climate data since 1940 with Matplotlib charts
- Natural language AI chat powered by Groq, which remembers the conversation
- Alerts for extreme heat, cold, wind, storms, heavy rain or snow, freezing rain and UV
- City comparison
- Travel weather advisor that explains why a month is recommended
- Climate change insights with measured winter and summer trends
- Text to speech responses
- Instant first screen, with location detection in the background
- City search with suggestions
- Temperature chart for the next 24 hours
- Dark and light mode
- Everything on one screen without scrolling on computers, and a scrolling layout on phones

## Tech Stack

- **Frontend** - React, Vite, Tailwind CSS, Recharts, Lucide icons, Manrope font
- **Backend** - Python, FastAPI
- **AI** - LangChain, Groq API
- **Data** - Open-Meteo API (live and historical), MET Norway (backup for live weather), OpenStreetMap Nominatim (place names)
- **Visualization** - Matplotlib
- **Hosting** - Vercel + Render

## Groq Model Configuration

Groq retires models periodically. Rather than hardcoding a model name in the source, the backend reads it from the `GROQ_MODEL` environment variable. If the variable is not set, the backend defaults to `openai/gpt-oss-20b`.

The currently available models can be listed by querying `https://api.groq.com/openai/v1/models` with your API key.

When a model is deprecated or becomes inaccessible, update the `GROQ_MODEL` value in your environment, for example in the Render dashboard, rather than changing code.

## Environment Variables

| Name | Required | Default | Purpose |
|------|----------|---------|---------|
| `GROQ_API_KEY` | Yes | none | API key for Groq, required for the AI chat features. Never commit this value. |
| `GROQ_MODEL` | No | `openai/gpt-oss-20b` | Which Groq model to use for the ChatGroq LLM. Update this when Groq retires a model. |

The frontend has one optional variable, `VITE_API_URL`, the address of the backend. `npm run dev` uses `http://localhost:8000` from `frontend/.env.development`. A production build uses the Render backend unless you set it.

Copy `backend/.env.example` to `backend/.env` and fill in your values before running locally.

## API Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/` | Welcome message and service status |
| GET | `/health` | Health check and active model configuration |
| POST | `/chat` | Send a natural language question to the AI agent |
| GET | `/weather/{city}` | Current weather for a city |
| GET | `/forecast/{city}` | 7 day forecast for a city |
| GET | `/alerts/{city}` | Extreme weather alerts for a city |
| GET | `/compare?city1={city}&city2={city}` | Compare the current weather in two cities |
| GET | `/travel/{city}` | Monthly averages and the best months to visit |
| GET | `/climate/{city}?start_year={year}` | Historical climate data with generated explanation |
| GET | `/location?lat={lat}&lon={lon}` | Reverse geocode coordinates to a city name |

`/weather`, `/forecast` and `/alerts` also accept `lat` and `lon`, for exact results when the city name is not unique. `/chat` takes `{"message": "...", "history": [{"role": "user", "text": "..."}]}`, where `history` is optional. AI messages in the history should also include the `action` and `data` they came with, so follow-up questions keep opening the right card.

Errors have a `detail` text. 404 means the place was not found, 502 and 503 mean an outside service failed.

## How the First Screen Loads

The browser asks Open-Meteo for the weather directly, so nothing waits for the backend to wake up. It starts with the last detected location, or Sundsvall on the first visit, and switches when the browser shares a location. A city the user picks in the meantime is never replaced. If Open-Meteo does not answer, the backend is used instead.

The detected location is rounded to about 1 km and saved only in the user's own browser. The rounded coordinates are sent to Open-Meteo, OpenStreetMap and the backend. The chat, alerts, comparison, travel advice and climate history still use the backend.

## How the Numbers Are Calculated

- **Climate change** is the change along a least squares trend line, not the last year minus the first. One unusual year therefore has little effect. Winter and summer get their own trend lines, and the seasons are swapped south of the equator. Data runs from 1940 to the last full year, over at least 10 years.
- **AI explanations** may only use measured numbers. If the text contains any other number, the app shows a plain summary instead.
- **Best months to visit** use the last 5 full years. A month scores 100 points, minus 4 for each degree outside 18 to 25°C and minus 1 for every 5 mm of rain, at most 40.

Example response from `/health`:

```json
{
  "status": "ok",
  "groq_model": "openai/gpt-oss-20b"
}
```

## Run Locally

### Backend

```bash
cd backend
python -m venv venv
source venv/Scripts/activate   # macOS and Linux: source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

### Tests

The tests use fake data, so they need no internet or API key.

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

## Troubleshooting

**The weather comes from MET Norway instead of Open-Meteo.** The `source` field shows which service answered. Open-Meteo limits requests per server address, and free hosting shares addresses between many apps. The backend then switches to MET Norway by itself. Climate history and travel advice need the Open-Meteo archive and return a 503 if it is unavailable.

**The chat says it is not configured, or that authentication failed.** `GROQ_API_KEY` is missing or invalid. The rest of the app works without it.

**The chat returns an error about model availability.** Groq has retired the configured model. Query `https://api.groq.com/openai/v1/models` to see what is currently active, then update `GROQ_MODEL` in your Render environment. No code change is needed.

**The first chat answer takes a long time.** The backend runs on Render's free tier, which spins down after inactivity. Waking it can take 50 seconds or more. The weather itself does not wait for this, and the chat shows a message while it wakes up.

## Built by

Shawal Basheer | Mid Sweden University (Mittuniversitetet), Sundsvall, Sweden
