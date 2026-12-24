"""
The AI part: understands chat questions and explains climate results.
"""
import logging
import os
import re
from functools import lru_cache

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_groq import ChatGroq

load_dotenv()
logger = logging.getLogger(__name__)

DEFAULT_MODEL = "openai/gpt-oss-20b"
ACTIONS = {"show_weather", "show_travel", "show_compare", "show_climate", "none"}


class AgentNotConfigured(Exception):
    """GROQ_API_KEY is missing."""


def model_name() -> str:
    return os.getenv("GROQ_MODEL") or DEFAULT_MODEL


@lru_cache(maxsize=1)
def get_llm():
    """Created on first use, so the weather still works when the key is missing."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise AgentNotConfigured("GROQ_API_KEY is not set")
    return ChatGroq(api_key=api_key, model=model_name(), temperature=0.3, timeout=30)


CHAT_PROMPT = """You are VäderAI, a smart and friendly weather intelligence assistant.
You help users with weather, climate history and travel planning.
The app shows a card with real data next to your answer. You cannot see that data.

ALWAYS answer in exactly this format, with nothing outside it:

RESPONSE: [your natural, friendly answer]
ACTION: [one of: show_weather, show_travel, show_compare, show_climate, none]
DATA: [city name, or city1,city2 for compare, or none]

ACTIONS:
- show_weather: weather now, today, tomorrow or this week in a specific place
- show_travel: best time to visit a specific place
- show_compare: compare two specific cities
- show_climate: past temperatures, climate change or warming in a specific place
- none: greetings, general knowledge, or no place is known

WHAT EACH CARD SHOWS. Never say a card shows anything else:
- show_weather: current weather and the forecast for the week
- show_travel: average temperature and rain for each month, with the best months marked.
  It has nothing about crowds, tourists, prices or events
- show_compare: current weather in the two cities
- show_climate: how yearly, winter and summer temperatures have changed

DATA RULES:
- For a country or region, use its capital or most representative city
- Write city names in English, without the country, unless the user means a
  less known city with the same name, for example: Paris, Texas
- For show_compare never add a country, only city1,city2
- Use the earlier conversation. If the user says "yes" to something you offered, or
  "what about Oslo?", work out what they mean and choose the matching action

RESPONSE RULES:
- Be conversational and brief, one to three sentences
- When an action shows a card, never state temperatures, amounts of change or best
  months yourself, because the card has the real values. Say what the card shows
- End with one short, relevant follow-up suggestion when it feels natural
- If a place is needed but unknown, ask for the city

EXAMPLES:

User: what is the weather in Tokyo?
RESPONSE: Here is the current weather in Tokyo, with the week ahead. Would you like to compare it with another city?
ACTION: show_weather
DATA: Tokyo

User: when should i go to Thailand
RESPONSE: I have pulled up the monthly temperature and rain for Bangkok, with the best months marked. Shall I check another destination too?
ACTION: show_travel
DATA: Bangkok

User: which is hotter Tokyo or Sydney
RESPONSE: Let me put Tokyo and Sydney side by side for you.
ACTION: show_compare
DATA: Tokyo,Sydney

User: whats weather changing in sweden for the past 35 years
RESPONSE: Here is the temperature history for Stockholm, including how winters and summers have changed. Want to see Gothenburg or Malmö as well?
ACTION: show_climate
DATA: Stockholm

User: what is humidity?
RESPONSE: Humidity is the amount of water vapour in the air. High humidity makes warm days feel hotter, because sweat evaporates more slowly.
ACTION: none
DATA: none

User: will it rain tomorrow?
RESPONSE: I can check that for you. Which city are you in?
ACTION: none
DATA: none"""


# The travel card only has temperature and rain, so an answer that opens it must not promise these.
NOT_ON_TRAVEL_CARD = re.compile(
    r"\b(crowd\w*|touris\w*|visitors?|busy|busier|busiest|quiet\w*|prices?|costs?|cheap\w*|"
    r"events?|festivals?|activit\w*)\b", re.IGNORECASE)


def parse_reply(raw: str) -> dict:
    """Split the model's text into response, action and data, and check each part."""
    action_match = re.search(r"^\W*ACTION\W*:\W*(\w+)", raw, re.IGNORECASE | re.MULTILINE)
    data_match = re.search(r"^\W*DATA\W*:[ \t]*(.*)$", raw, re.IGNORECASE | re.MULTILINE)

    # The answer may use several lines: keep everything up to ACTION or DATA.
    response = re.split(r"^\W*(?:ACTION|DATA)\W*:", raw, maxsplit=1,
                        flags=re.IGNORECASE | re.MULTILINE)[0]
    response = re.sub(r"^\W*RESPONSE\W*:[\s*]*", "", response, flags=re.IGNORECASE).strip()

    action = action_match.group(1).lower() if action_match else "none"
    data = data_match.group(1).strip(" *[]\"'\r") if data_match else ""

    if action not in ACTIONS or not data or data.lower() == "none":
        action, data = "none", "none"
    if action == "show_compare":
        cities = [city.strip() for city in data.split(",") if city.strip()]
        if len(cities) == 2:
            data = ",".join(cities)
        else:
            action, data = "none", "none"
    if action == "show_travel" and NOT_ON_TRAVEL_CARD.search(response):
        response = (f"Here is the average temperature and rain for each month in {data}, "
                    "with the best months marked. It covers weather only, not crowds or prices.")

    return {
        "response": response or "Sorry, I did not catch that. Could you ask in another way?",
        "action": action,
        "data": data,
    }


def ask_agent(question: str, history: list = None) -> dict:
    """
    history is a list of {"role", "text", "action", "data"}, oldest first.
    Earlier answers are shown to the model in the full RESPONSE/ACTION/DATA format.
    It copies the style of its own answers, so with text alone it stops sending actions.
    """
    messages = [SystemMessage(content=CHAT_PROMPT)]
    for item in history or []:
        if item["role"] == "user":
            messages.append(HumanMessage(content=item["text"]))
        else:
            messages.append(AIMessage(
                content=f"RESPONSE: {item['text']}\nACTION: {item['action']}\nDATA: {item['data']}"
            ))
    messages.append(HumanMessage(content=question))
    return parse_reply(get_llm().invoke(messages).content)


# ---------- Climate explanation ----------

def describe_change(value) -> str:
    if value is None:
        return "could not be measured"
    if value == 0:
        return "have stayed about the same"
    return f"have become {abs(value)}°C {'warmer' if value > 0 else 'cooler'}"


def plain_explanation(climate: dict) -> str:
    """Built only from measured values. Used when the AI is unavailable or adds numbers."""
    period = f"between {climate['start_year']} and {climate['end_year']}"
    overall = describe_change(climate["temp_change"]).replace("have", "has", 1)
    return "\n".join([
        f"OVERALL: The average temperature in {climate['city']} {overall} {period}.",
        f"WINTERS: Winters {describe_change(climate['winter_change'])} over the period.",
        f"SUMMERS: Summers {describe_change(climate['summer_change'])} over the period.",
        f"TREND: The warmest year was {climate['warmest_year']} and the coldest was {climate['coldest_year']}.",
    ])


def only_known_numbers(text: str, climate: dict) -> bool:
    """True if every number in the text is one we measured."""
    known = [v for v in climate.values() if isinstance(v, (int, float))]
    allowed = {abs(float(v)) for v in known}
    found = re.findall(r"\d+(?:[.,]\d+)?", text)
    return all(float(n.replace(",", ".")) in allowed for n in found)


def explain_climate(climate: dict) -> str:
    fallback = plain_explanation(climate)
    prompt = f"""You are VäderAI, a climate expert. Rewrite these facts in a friendly,
conversational way for someone without a science background.

{fallback}

Keep exactly the same four lines, each starting with OVERALL:, WINTERS:, SUMMERS: or TREND:.
One sentence per line. Do not add any number, forecast or fact that is not above."""
    try:
        text = get_llm().invoke([HumanMessage(content=prompt)]).content
    except Exception as exc:  # the chart is still useful without the AI text
        logger.warning("AI explanation failed, using plain text: %s", exc)
        return fallback

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    labels = [line.split(":")[0] for line in lines]
    if labels != ["OVERALL", "WINTERS", "SUMMERS", "TREND"] or not only_known_numbers(text, climate):
        logger.warning("AI explanation did not match the data, using plain text")
        return fallback
    return "\n".join(lines)
