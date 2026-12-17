"""Recommend Codeforces problems for a student's weakest tags.

Rules:
  * difficulty between the student's rating and rating + STEP_UP
    (a little harder than what they are used to, never far above);
  * has the weak tag;
  * not solved yet by the student;
  * no unrated problems and no Gym problems;
  * popular problems first (more solvers = clearer statement, better editorial),
    then the ones closest to the student's rating.
"""

from __future__ import annotations

from dataclasses import dataclass

from .weakness import TagStats, problem_key

STEP_UP = 200
PER_TAG = 5


@dataclass
class Recommendation:
    key: str
    name: str
    rating: int
    tags: tuple[str, ...]
    solved_count: int
    for_tag: str
    url: str


def problem_url(problem: dict) -> str:
    return f"https://codeforces.com/problemset/problem/{problem['contestId']}/{problem['index']}"


def recommend(problemset: dict, weakest: list[TagStats], solved_keys: set[str],
              rating: int, per_tag: int = PER_TAG, step_up: int = STEP_UP) -> list[Recommendation]:
    """problemset is the raw result of problemset.problems: {problems, problemStatistics}."""
    solved_count = {
        f"{s['contestId']}{s['index']}": s.get("solvedCount", 0)
        for s in problemset.get("problemStatistics", [])
    }
    # Round down to the nearest 100, as Codeforces ratings are multiples of 100.
    lo = max(800, (rating // 100) * 100)
    hi = lo + step_up

    picked: set[str] = set()
    out: list[Recommendation] = []
    for weak in weakest:
        candidates = []
        for p in problemset.get("problems", []):
            key = problem_key(p)
            r = p.get("rating")
            if key is None or r is None or key in solved_keys or key in picked:
                continue
            if not (lo <= r <= hi) or weak.tag not in p.get("tags", ()):
                continue
            candidates.append((p, key))
        candidates.sort(key=lambda pk: (-solved_count.get(pk[1], 0), abs(pk[0]["rating"] - rating)))
        for p, key in candidates[:per_tag]:
            picked.add(key)
            out.append(Recommendation(
                key=key, name=p.get("name", ""), rating=p["rating"],
                tags=tuple(p.get("tags", ())), solved_count=solved_count.get(key, 0),
                for_tag=weak.tag, url=problem_url(p),
            ))
    return out
