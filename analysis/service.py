"""The one function the web pages call: everything a student's dashboard needs.

    from analysis.service import get_student_analysis
    data = get_student_analysis("tourist")

Reads only our own tables (CFProfile, Submission, Problem) — never Codeforces —
so pages stay fast even when Codeforces is down. The result is cached until the
next sync of that handle.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from django.core.cache import cache

from codeforces.models import CFProfile, Problem, Submission

from .adapters import chart_data, problem_dict, problemset_dict, submission_dicts
from .recommend import STEP_UP, Recommendation, recommend
from .weakness import TagStats, analyze

CACHE_SECONDS = 24 * 60 * 60


@dataclass
class StudentAnalysis:
    handle: str
    rating: int                      # rating used for the analysis (estimated if unrated)
    is_rated: bool
    solved_count: int
    weakest: list[TagStats] = field(default_factory=list)
    recommendations: list[Recommendation] = field(default_factory=list)
    chart: dict = field(default_factory=dict)
    syncing: bool = False            # first sync still running: show a "please wait" state

    def recommendations_for(self, tag: str) -> list[Recommendation]:
        return [r for r in self.recommendations if r.for_tag == tag]


    @property
    def topics(self) -> list[tuple[TagStats, list[Recommendation]]]:
        """(weak topic, its recommended problems), in weakness order, for templates."""
        return [(w, self.recommendations_for(w.tag)) for w in self.weakest]

def _cache_key(profile: CFProfile) -> str:
    stamp = profile.last_synced_at.timestamp() if profile.last_synced_at else "never"
    return f"analysis:v2:{profile.handle}:{stamp}"


def get_student_analysis(handle: str) -> StudentAnalysis | None:
    """None if we have never heard of this handle."""
    profile = CFProfile.objects.filter(handle__iexact=handle).first()
    if profile is None:
        return None
    if profile.last_synced_at is None:
        return StudentAnalysis(handle=profile.handle, rating=0, is_rated=False,
                               solved_count=0, syncing=True)

    key = _cache_key(profile)
    cached = cache.get(key)
    if cached is not None:
        return cached

    result = _compute(profile)
    cache.set(key, result, CACHE_SECONDS)
    return result


def _compute(profile: CFProfile) -> StudentAnalysis:
    rows = list(
        Submission.objects.filter(handle=profile)
        .values_list("problem_key", "verdict", "created_at")
    )
    keys = {r[0] for r in rows}
    problems = {
        p.problem_key: problem_dict(p.problem_key, p.name, p.rating, p.tags)
        for p in Problem.objects.filter(problem_key__in=keys)
    }
    submissions = submission_dicts(rows, problems)

    result = analyze(submissions, profile.rating)
    rating, weakest = result["rating"], result["weakest"]

    # Only load candidate problems: right difficulty and at least one weak tag.
    lo = max(800, (rating // 100) * 100)
    candidates = Problem.objects.filter(
        rating__gte=lo, rating__lte=lo + STEP_UP,
        tags__overlap=[w.tag for w in weakest],
    ).values_list("problem_key", "name", "rating", "tags", "solved_count")
    recs = recommend(problemset_dict(candidates), weakest, result["solved_keys"], rating)

    return StudentAnalysis(
        handle=profile.handle,
        rating=rating,
        is_rated=profile.rating is not None,
        solved_count=len(result["solved_keys"]),
        weakest=weakest,
        recommendations=recs,
        chart=chart_data(result["stats"]),
        syncing=profile.is_syncing,
    )
