import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import agent
import http_client


@pytest.fixture(autouse=True)
def fresh_state(monkeypatch):
    """Every test starts with an empty cache and without a Groq key."""
    http_client.clear_cache()
    real_get_llm = agent.get_llm  # a test may replace it
    real_get_llm.cache_clear()
    monkeypatch.setenv("GROQ_API_KEY", "")
    yield
    real_get_llm.cache_clear()
