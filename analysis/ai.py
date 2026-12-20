"""AI helpers (optional): a hint for one suggested problem, and a lesson plan for a group.

Server-side only: the browser never sees the key. Only numbers, tags and problem names are sent,
never names, emails or handles. Answers are cached (a hint is the same for every student), and every
failure raises AIUnavailable so the page can show a calm message instead of an error."""
import hashlib
import logging
import re

import requests
from django.conf import settings
from django.core.cache import cache
from django.utils.translation import gettext as _

log = logging.getLogger(__name__)

HINT_TTL = 60 * 60 * 24 * 7   # a hint for a problem does not change
PLAN_TTL = 60 * 60 * 6
MAX_CHARS = 1800


class AIUnavailable(Exception):
    """No key, network error, timeout, bad answer: the caller shows a friendly message."""


def enabled() -> bool:
    return bool(settings.AI_API_KEY)


def _language(lang: str) -> str:
    if (lang or "").startswith("ar"):
        return ("Egyptian Arabic, simple words. Keep technical terms (greedy, brute force, "
                "binary search, overflow...) and problem names in English")
    return "English"


def _clean(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)      # reasoning models
    text = re.sub(r"<think>.*", "", text, flags=re.S)               # thinking cut off by the token limit
    text = text.replace("**", "").replace("__", "").replace("`", "")
    text = re.sub(r"^\s*#+\s*", "", text, flags=re.M)                # markdown headings
    return text.strip()[:MAX_CHARS]


def complete(system: str, user: str, max_tokens: int = 500) -> str:
    if not enabled():
        raise AIUnavailable("no key")
    try:
        res = requests.post(
            settings.AI_BASE_URL.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {settings.AI_API_KEY}"},
            json={
                "model": settings.AI_MODEL,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "max_tokens": max_tokens,
                "temperature": 0.4,
            },
            timeout=settings.AI_TIMEOUT,
        )
        res.raise_for_status()
        choice = res.json()["choices"][0]
        text = _clean(choice["message"].get("content") or "")
    except (requests.RequestException, KeyError, IndexError, TypeError, ValueError) as exc:
        log.warning("AI request failed: %s", type(exc).__name__)    # never log the key or the body
        raise AIUnavailable(type(exc).__name__) from exc
    if not text:
        log.warning("AI empty answer (finish_reason=%s)", choice.get("finish_reason"))
        raise AIUnavailable("empty answer")
    return text


HINT_SYSTEM = """You are a competitive programming coach for ICPC students.
Give ONE hint for the Codeforces problem below, at the requested level:
- level 1: only the direction to think in, one or two sentences;
- level 2: the key idea, two or three sentences;
- level 3: an outline of the approach as 2 to 4 short numbered steps, but leave the last step
  for the student: never state the final answer, the exact condition or the formula.
Never write code. Never give a full solution. No greetings, no titles.
If you are not sure which problem this is, reply with exactly: UNSURE
Reply in {language}."""

PLAN_SYSTEM = """You are an experienced ICPC coach preparing a 60-minute training session.
Write the plan as exactly 5 lines, one per section, in this order. Start each line with its label
copied exactly as written here, then a colon, then the content:
{labels}
Warm-up uses only the warm-up problems, practice only the practice problems, homework only the
homework problems. Never repeat a problem in two sections. Mention problems by name and code.
The idea: explain the technique in one or two sentences. Common mistakes: two or three short points.
No code, no solutions. At most 170 words. No greetings, no titles, no markdown.
Reply in {language}."""

PLAN_LABELS = {
    "ar": ["تسخين (10 دقايق)", "الفكرة (15 دقيقة)", "تدريب (25 دقيقة)", "أخطاء شائعة (5 دقايق)", "واجب"],
    "en": ["Warm-up (10 min)", "The idea (15 min)", "Practice (25 min)", "Common mistakes (5 min)", "Homework"],
}


def problem_hint(problem, level: int, lang: str) -> str:
    key = f"ai:hint:v2:{problem.problem_key}:{level}:{lang}"
    cached = cache.get(key)
    if cached:
        return cached
    tags = ", ".join(problem.tags or []) or "unknown"
    user = (f"Problem {problem.problem_key}: {problem.name} (rating {problem.rating or 'unrated'}, "
            f"tags: {tags}). Hint level {level} of 3.")
    text = complete(HINT_SYSTEM.format(language=_language(lang)), user, max_tokens=900)
    if text.strip().upper().startswith("UNSURE"):
        text = _("مش متأكدين من المسألة دي. ارجع لنصها على Codeforces.")
    cache.set(key, text, HINT_TTL)
    return text


def _plan_problems(lines: list[str]) -> str:
    """Split the problems in code so no problem appears in two sections (easiest first)."""
    n = len(lines)
    w = 2 if n >= 5 else min(n, 1)
    h = 2 if n >= 6 else (1 if n >= 3 else 0)
    warm, practice, homework = lines[:w], lines[w:n - h], lines[n - h:]
    parts = []
    for title, items, empty in (("Warm-up problems", warm, "none"),
                                ("Practice problems", practice, "none: continue with the warm-up problems"),
                                ("Homework problems", homework, "none: re-solve a session problem alone, without notes")):
        parts.append(f"{title}:\n" + ("\n".join(f"- {line}" for line in items) or f"- {empty}"))
    return "\n".join(parts)


def lesson_plan(*, tag: str, lo: int, hi: int, count: int, total: int, ratings: list[int], problems, lang: str) -> str:
    problem_lines = [f"{p.name} ({p.problem_key}, rating {p.rating})" for p in problems]
    digest = hashlib.sha1("|".join([tag, str(lo), str(count), str(total), *problem_lines]).encode()).hexdigest()[:16]
    key = f"ai:plan:v2:{digest}:{lang}"
    cached = cache.get(key)
    if cached:
        return cached
    spread = f"{min(ratings)}-{max(ratings)}" if ratings else "unknown"
    user = (f"Topic: {tag}. Problem ratings for the session: {lo}-{hi}.\n"
            f"{count} of {total} students have this topic among their 3 weakest. Student ratings: {spread}.\n"
            + _plan_problems(problem_lines))
    labels = PLAN_LABELS["ar" if (lang or "").startswith("ar") else "en"]
    system = PLAN_SYSTEM.format(labels="\n".join(labels), language=_language(lang))
    text = complete(system, user, max_tokens=3000)
    cache.set(key, text, PLAN_TTL)
    return text
