"""Tiny Codeforces API client.

Codeforces allows about one call every 2 seconds per IP, so every call goes through
`call()`, which waits between calls and retries once when Codeforces says it is busy.
Only public methods are used: no API key, no user password, ever.
"""
import time

import requests

BASE_URL = "https://codeforces.com/api/"
MIN_GAP_SECONDS = 2.1
TIMEOUT_SECONDS = 30
USER_AGENT = "Darb (BATU ICPC training platform)"

_last_call = 0.0


class CodeforcesError(Exception):
    """Codeforces answered with status FAILED (e.g. unknown handle)."""


def call(method: str, **params):
    global _last_call
    for attempt in range(2):
        wait = MIN_GAP_SECONDS - (time.monotonic() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.monotonic()
        response = requests.get(
            BASE_URL + method, params=params, timeout=TIMEOUT_SECONDS,
            headers={"User-Agent": USER_AGENT},
        )
        if response.status_code == 503 and attempt == 0:
            time.sleep(5)  # Codeforces is busy: back off once
            continue
        data = response.json()
        if data.get("status") == "OK":
            return data["result"]
        comment = data.get("comment", "")
        if "limit exceeded" in comment.lower() and attempt == 0:
            time.sleep(5)
            continue
        raise CodeforcesError(comment or f"HTTP {response.status_code}")
    raise CodeforcesError("Codeforces is busy, try again later")
