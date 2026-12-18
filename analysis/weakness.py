"""Find a student's weakest Codeforces topics (tags).

Pure Python: no Django, no network. Input is the raw JSON that the Codeforces
API returns (user.status submissions), so it works the same on saved fixture
files and on live data.

How a tag's weakness score is built (higher = weaker):
  * Only problems near the student's level count: rating within ±BAND of the
    student's rating ("in band"). Problems far above or below say little.
  * fail_rate   — share of in-band problems with this tag that the student
                  tried but never solved.
  * avg_wrong   — average wrong submissions before the first accepted one
                  (or in total, if never accepted), capped and scaled to 0..1.
  * core penalty — a CORE tag (one every contestant must know) that is within
                  the student's reach and has fewer than MIN_SOLVED_IN_BAND
                  solved problems in band gets up to +CORE_PENALTY, scaled by
                  how many are missing (0 solved = full penalty, 2 solved =
                  a third). Not practising a core topic is a weakness too.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import median

BAND = 200
MIN_SOLVED_IN_BAND = 3
CORE_PENALTY = 0.6
W_FAIL = 0.6
W_WRONG = 0.4
WRONG_CAP = 4  # 4+ wrong attempts on average counts as the maximum
DEFAULT_RATING = 800
GYM_MIN_CONTEST_ID = 100_000

# Core tags and the rating from which a contestant is expected to handle them.
# A core tag is only counted as "not practised" once it is within reach
# (student rating + BAND >= this level): binary search is no weakness at 800.
CORE_TAG_LEVEL = {
    "implementation": 800, "math": 800, "greedy": 800, "brute force": 800,
    "sortings": 900, "strings": 1000, "constructive algorithms": 1000,
    "number theory": 1100, "binary search": 1200, "two pointers": 1200,
    "dp": 1300, "data structures": 1300, "graphs": 1400,
    "dfs and similar": 1400, "trees": 1500,
}
CORE_TAGS = frozenset(CORE_TAG_LEVEL)

# Why a tag is weak. Codes, not sentences, so the page can show them in any language.
FAILED_MANY = "failed_many"                # failed, attempted
MANY_WRONG = "many_wrong"                  # avg_wrong
CORE_NOT_PRACTISED = "core_not_practised"  # (no numbers)
CORE_FEW_SOLVED = "core_few_solved"        # solved
REASON_CODES = (FAILED_MANY, MANY_WRONG, CORE_NOT_PRACTISED, CORE_FEW_SOLVED)

# Verdicts that mean "the solution was judged and was wrong".
# COMPILATION_ERROR, SKIPPED, TESTING etc. are not counted as wrong attempts.
WRONG_VERDICTS = frozenset({
    "WRONG_ANSWER", "TIME_LIMIT_EXCEEDED", "MEMORY_LIMIT_EXCEEDED",
    "RUNTIME_ERROR", "IDLENESS_LIMIT_EXCEEDED", "PRESENTATION_ERROR",
    "CHALLENGED", "PARTIAL",
})


def problem_key(problem: dict) -> str | None:
    """'1520D' for a normal problem; None for Gym or problems with no contest."""
    cid = problem.get("contestId")
    if cid is None or cid >= GYM_MIN_CONTEST_ID:
        return None
    return f"{cid}{problem.get('index', '')}"


@dataclass
class Attempt:
    key: str
    rating: int | None
    tags: tuple[str, ...]
    solved: bool = False
    wrong: int = 0  # wrong submissions before the first AC (or in total)


def summarize_attempts(submissions: list[dict]) -> dict[str, Attempt]:
    """Collapse a user's submissions into one Attempt per problem."""
    attempts: dict[str, Attempt] = {}
    # Codeforces returns newest first; walk oldest first so "before AC" is right.
    for sub in sorted(submissions, key=lambda s: s.get("creationTimeSeconds", 0)):
        problem = sub.get("problem", {})
        key = problem_key(problem)
        if key is None:
            continue
        verdict = sub.get("verdict")
        # CE, SKIPPED, TESTING... say nothing about skill: the problem is not
        # "tried" (this also hides the handle-verification Compilation Error).
        if verdict != "OK" and verdict not in WRONG_VERDICTS:
            continue
        att = attempts.get(key)
        if att is None:
            att = Attempt(key=key, rating=problem.get("rating"),
                          tags=tuple(problem.get("tags", ())))
            attempts[key] = att
        if att.solved:
            continue  # anything after the first AC does not matter
        if verdict == "OK":
            att.solved = True
        elif verdict in WRONG_VERDICTS:
            att.wrong += 1
    return attempts

def estimate_rating(user_rating: int | None, attempts: dict[str, Attempt]) -> int:
    """The user's contest rating; for unrated users, the median of solved ratings."""
    if user_rating:
        return int(user_rating)
    solved = [a.rating for a in attempts.values() if a.solved and a.rating]
    return int(median(solved)) if solved else DEFAULT_RATING


@dataclass
class TagStats:
    tag: str
    attempted: int = 0        # in-band problems tried
    solved: int = 0           # in-band problems solved
    failed: int = 0           # in-band problems tried, never solved
    wrong_total: int = 0
    solved_all_levels: int = 0
    is_core: bool = False
    fail_rate: float = 0.0
    avg_wrong: float = 0.0
    score: float = 0.0
    # Each reason is {"code": <one of REASON_CODES>, ...numbers}; the page turns it
    # into a sentence in the user's language (see templates/partials/weakness_reason.html).
    reasons: list[dict] = field(default_factory=list)


def tag_stats(attempts: dict[str, Attempt], rating: int, band: int = BAND) -> dict[str, TagStats]:
    stats: dict[str, TagStats] = {t: TagStats(tag=t, is_core=True) for t in CORE_TAGS}
    lo, hi = rating - band, rating + band
    for att in attempts.values():
        in_band = att.rating is not None and lo <= att.rating <= hi
        for tag in att.tags:
            if tag.startswith("*"):  # e.g. "*special" — not a real topic
                continue
            st = stats.setdefault(tag, TagStats(tag=tag, is_core=tag in CORE_TAGS))
            if att.solved:
                st.solved_all_levels += 1
            if not in_band:
                continue
            st.attempted += 1
            st.wrong_total += att.wrong
            if att.solved:
                st.solved += 1
            else:
                st.failed += 1

    for st in stats.values():
        if st.attempted:
            st.fail_rate = st.failed / st.attempted
            st.avg_wrong = st.wrong_total / st.attempted
        wrong_scaled = min(st.avg_wrong, WRONG_CAP) / WRONG_CAP
        st.score = W_FAIL * st.fail_rate + W_WRONG * wrong_scaled
        if st.fail_rate >= 0.5 and st.attempted >= 2:
            st.reasons.append({"code": FAILED_MANY, "failed": st.failed, "attempted": st.attempted})
        if st.avg_wrong >= 2:
            st.reasons.append({"code": MANY_WRONG, "avg_wrong": round(st.avg_wrong, 1)})
        in_reach = rating + band >= CORE_TAG_LEVEL.get(st.tag, 10**9)
        if st.is_core and in_reach and st.solved < MIN_SOLVED_IN_BAND:
            missing = MIN_SOLVED_IN_BAND - st.solved
            st.score += CORE_PENALTY * missing / MIN_SOLVED_IN_BAND
            if st.attempted == 0:
                st.reasons.append({"code": CORE_NOT_PRACTISED})
            else:
                st.reasons.append({"code": CORE_FEW_SOLVED, "solved": st.solved})
        st.score = round(st.score, 3)
    return stats


def weakest_tags(stats: dict[str, TagStats], top: int = 3) -> list[TagStats]:
    """Highest score first; ties: more failures, then the more basic core tag, then name."""
    ranked = sorted(stats.values(), key=lambda s: (-s.score, -s.failed,
                                                   CORE_TAG_LEVEL.get(s.tag, 10**9), s.tag))
    return [s for s in ranked if s.score > 0][:top]


def analyze(submissions: list[dict], user_rating: int | None, top: int = 3) -> dict:
    """One call for the rest of the app: everything the dashboard needs."""
    attempts = summarize_attempts(submissions)
    rating = estimate_rating(user_rating, attempts)
    stats = tag_stats(attempts, rating)
    return {
        "rating": rating,
        "attempts": attempts,
        "stats": stats,
        "weakest": weakest_tags(stats, top),
        "solved_keys": {k for k, a in attempts.items() if a.solved},
    }
