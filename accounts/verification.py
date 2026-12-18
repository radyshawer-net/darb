"""Proving "this Codeforces handle is mine" with one Compilation Error.

The student submits code that does not compile on `problem_key` inside the window
(settings.VERIFICATION_WINDOW_MINUTES). Only the account owner can submit from that
account, and a Compilation Error does not change their rating or stats.
"""
import re
import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model

from codeforces import cf_api

HANDLE_RE = re.compile(r"^[A-Za-z0-9_.\-]{3,24}$")

# Easy, famous problems that every handle can open. One is picked at random per attempt.
VERIFY_PROBLEMS = {
    "4A": "Watermelon",
    "1A": "Theatre Square",
    "71A": "Way Too Long Words",
    "158A": "Next Round",
    "231A": "Team",
    "282A": "Bit++",
    "112A": "Petya and Strings",
}

CLOCK_SKEW = timedelta(seconds=60)  # Codeforces and our server clocks may differ a little


class HandleError(Exception):
    """A message we can show to the student as is."""


def problem_url(key: str) -> str:
    m = re.match(r"^(\d+)([A-Za-z]\d?)$", key)
    return f"https://codeforces.com/problemset/problem/{m.group(1)}/{m.group(2)}" if m else "https://codeforces.com/"


def pick_problem() -> str:
    return secrets.choice(sorted(VERIFY_PROBLEMS))


def canonical_handle(raw: str) -> str:
    """Checks the format and that the handle exists. Returns Codeforces' spelling."""
    handle = (raw or "").strip()
    if not HANDLE_RE.match(handle):
        raise HandleError("invalid")
    try:
        return cf_api.call("user.info", handles=handle)[0]["handle"]
    except cf_api.CodeforcesError as e:
        if "not found" in str(e).lower():
            raise HandleError("not_found") from e
        raise HandleError("codeforces_down") from e
    except (OSError, ValueError, KeyError, IndexError) as e:
        raise HandleError("codeforces_down") from e


def handle_taken(handle: str, by_user) -> bool:
    User = get_user_model()
    return User.objects.filter(cf_verified=True, cf_handle__iexact=handle).exclude(pk=by_user.pk).exists()


def found_compile_error(handle: str, problem_key: str, since) -> bool:
    """True if `handle` got COMPILATION_ERROR on `problem_key` after `since`."""
    try:
        subs = cf_api.call("user.status", handle=handle, count=30)
    except (cf_api.CodeforcesError, OSError, ValueError) as e:
        raise HandleError("codeforces_down") from e
    after = (since - CLOCK_SKEW).timestamp()
    for s in subs:
        p = s.get("problem", {})
        key = f"{p.get('contestId', '')}{p.get('index', '')}"
        if key == problem_key and s.get("verdict") == "COMPILATION_ERROR" and s.get("creationTimeSeconds", 0) >= after:
            return True
    return False
