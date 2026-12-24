"""
One shared way to call outside weather services.

Every request goes through fetch_json, which adds three things:
1. a timeout, so a slow service cannot hang the app
2. a cache, so the same question is not sent twice within a few minutes
3. one clear error type, so the API can answer properly when a service is down
"""
import threading
import time
from collections import OrderedDict

import requests

TIMEOUT_SECONDS = 20
MAX_CACHE_ENTRIES = 100
# Kept free of personal details. Nominatim and MET Norway ask apps to identify themselves.
USER_AGENT = "VaderAI/2.0"

_cache = OrderedDict()  # key -> (time it expires, data)
_cache_lock = threading.Lock()
# Identical requests share a lock, so three parallel calls for one city send only one request.
_request_locks = [threading.Lock() for _ in range(32)]


class ServiceUnavailable(Exception):
    """An outside service failed, timed out or refused the request."""


def clear_cache():
    with _cache_lock:
        _cache.clear()


def _read_cache(key):
    with _cache_lock:
        saved = _cache.get(key)
        if saved and saved[0] > time.time():
            _cache.move_to_end(key)
            return saved[1]
    return None


def _write_cache(key, data, ttl):
    with _cache_lock:
        _cache[key] = (time.time() + ttl, data)
        _cache.move_to_end(key)
        while len(_cache) > MAX_CACHE_ENTRIES:
            _cache.popitem(last=False)


def fetch_json(url: str, params: dict, ttl: int = 600) -> dict:
    """GET a URL and return its JSON. ttl is how many seconds to remember the answer."""
    key = (url, repr(sorted(params.items())))

    with _request_locks[hash(key) % len(_request_locks)]:
        data = _read_cache(key)
        if data is not None:
            return data
        try:
            response = requests.get(
                url,
                params=params,
                headers={"User-Agent": USER_AGENT},
                timeout=TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise ServiceUnavailable(f"{url} failed: {exc}") from exc
        _write_cache(key, data, ttl)
        return data
