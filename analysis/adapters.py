"""Turn rows from our database into the Codeforces-API shape that analysis/ expects.

Pure Python (no Django import), so it is unit-tested without a database.
The ORM side lives in analysis/service.py and only passes plain values in here.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Iterable

_KEY_RE = re.compile(r"^(\d+)([A-Za-z]\w*)$")


def split_problem_key(key: str) -> tuple[int, str] | None:
    """'1520A' -> (1520, 'A'); '1906B1' -> (1906, 'B1'); bad key -> None."""
    m = _KEY_RE.match(key or "")
    if not m:
        return None
    return int(m.group(1)), m.group(2)


def problem_dict(key: str, name: str = "", rating: int | None = None,
                 tags: Iterable[str] = ()) -> dict | None:
    parts = split_problem_key(key)
    if parts is None:
        return None
    cid, index = parts
    return {"contestId": cid, "index": index, "name": name,
            "rating": rating, "tags": list(tags or ())}


def submission_dicts(rows: Iterable[tuple[str, str, datetime]],
                     problems: dict[str, dict]) -> list[dict]:
    """rows: (problem_key, verdict, created_at). problems: key -> problem_dict.

    A submission whose problem is not in our problem bank is kept with no rating
    and no tags: it still counts as solved, it just adds nothing to any tag.
    """
    out = []
    for key, verdict, created_at in rows:
        problem = problems.get(key) or problem_dict(key)
        if problem is None:
            continue
        out.append({
            "creationTimeSeconds": int(created_at.timestamp()),
            "verdict": verdict,
            "problem": problem,
        })
    return out


def problemset_dict(rows: Iterable[tuple[str, str, int | None, list[str], int]]) -> dict:
    """rows: (problem_key, name, rating, tags, solved_count) -> problemset.problems shape."""
    problems, stats = [], []
    for key, name, rating, tags, solved_count in rows:
        p = problem_dict(key, name, rating, tags)
        if p is None:
            continue
        problems.append(p)
        stats.append({"contestId": p["contestId"], "index": p["index"],
                      "solvedCount": solved_count or 0})
    return {"problems": problems, "problemStatistics": stats}


def chart_data(stats: dict, top: int = 8) -> dict:
    """Bar chart for the dashboard: the tags the student worked on most.

    Returns {"labels": [...], "solved": [...], "failed": [...]} — ready for Chart.js.
    """
    worked = [s for s in stats.values() if s.solved_all_levels or s.failed]
    worked.sort(key=lambda s: (-(s.solved_all_levels + s.failed), s.tag))
    worked = worked[:top]
    return {
        "labels": [s.tag for s in worked],
        "solved": [s.solved_all_levels for s in worked],
        "failed": [s.failed for s in worked],
    }
