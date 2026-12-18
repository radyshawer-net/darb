"""Bring Codeforces data into our tables. The worker runs this every 2 minutes.

    python manage.py sync_cf                 # due handles (max 5 per run) + problemset once a day
    python manage.py sync_cf --handle tourist
    python manage.py sync_cf --problems      # force the problemset refresh

Which handles are "due":
  - verified users and group members that have no CFProfile yet (first sync),
  - profiles whose refresh was requested (refresh button),
  - profiles not synced for --stale-hours (default 6).
Pages never call Codeforces: they only read these tables (analysis.service).
"""
from datetime import datetime, timedelta, timezone as dt_tz

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db.models import Max, Q
from django.utils import timezone

from codeforces import cf_api
from codeforces.models import CFProfile, Problem, Submission
from groups.models import GroupMember

PROBLEMSET_MAX_AGE = timedelta(hours=24)


def _fields(model) -> set[str]:
    return {f.name for f in model._meta.get_fields() if getattr(f, "concrete", False)}


def _keep(model, values: dict) -> dict:
    names = _fields(model)
    return {k: v for k, v in values.items() if k in names}


def _source_value() -> str:
    field = Submission._meta.get_field("source")
    if not field.choices:
        return "codeforces"
    values = [c[0] for c in field.choices]
    return next((v for v in values if "cf" in str(v).lower() or "codeforces" in str(v).lower()), values[0])


def sync_problemset(now) -> int:
    ps = cf_api.call("problemset.problems")
    solved = {f"{s['contestId']}{s['index']}": s.get("solvedCount", 0)
              for s in ps.get("problemStatistics", []) if "contestId" in s}
    rating_nullable = Problem._meta.get_field("rating").null
    rows = []
    for p in ps.get("problems", []):
        if "contestId" not in p or (p.get("rating") is None and not rating_nullable):
            continue
        key = f"{p['contestId']}{p['index']}"
        rows.append(Problem(**_keep(Problem, {
            "problem_key": key, "name": p.get("name", ""), "rating": p.get("rating"),
            "tags": p.get("tags", []), "solved_count": solved.get(key, 0), "synced_at": now,
        })))
    update = [f for f in ("name", "rating", "tags", "solved_count", "synced_at") if f in _fields(Problem)]
    Problem.objects.bulk_create(rows, batch_size=2000, update_conflicts=True,
                                unique_fields=["problem_key"], update_fields=update)
    return len(rows)


def due_handles(stale_hours: int, limit: int) -> list[str]:
    stale = timezone.now() - timedelta(hours=stale_hours)
    User = get_user_model()
    wanted = set(User.objects.filter(cf_verified=True).exclude(cf_handle="").values_list("cf_handle", flat=True))
    wanted |= set(GroupMember.objects.values_list("handle", flat=True))
    known = {h.lower() for h in CFProfile.objects.values_list("handle", flat=True)}
    new = sorted(h for h in wanted if h.lower() not in known)

    refresh_filter = Q(last_synced_at__lt=stale)
    if "refresh_requested_at" in _fields(CFProfile):
        refresh_filter |= Q(refresh_requested_at__isnull=False)
    wanted_lower = {h.lower() for h in wanted}
    old = [p.handle for p in CFProfile.objects.filter(refresh_filter).order_by("last_synced_at")
           if p.handle.lower() in wanted_lower]
    return (new + old)[:limit]


def sync_handle(handle: str, source: str) -> tuple[str, int]:
    """Returns (canonical handle, number of submissions stored)."""
    info = cf_api.call("user.info", handles=handle)[0]
    canonical = info["handle"]
    profile, _ = CFProfile.objects.update_or_create(
        handle=canonical, defaults=_keep(CFProfile, {"is_syncing": True}),
    )
    try:
        history = cf_api.call("user.rating", handle=canonical)
        subs = cf_api.call("user.status", handle=canonical)
        rows = []
        for s in subs:
            p = s.get("problem", {})
            if "contestId" not in p or "id" not in s:
                continue
            rows.append(Submission(**_keep(Submission, {
                "handle": profile, "source": source, "external_id": str(s["id"]),
                "problem_key": f"{p['contestId']}{p['index']}",
                "verdict": s.get("verdict") or "",
                "created_at": datetime.fromtimestamp(s["creationTimeSeconds"], tz=dt_tz.utc),
            })))
        Submission.objects.bulk_create(
            rows, batch_size=1000, update_conflicts=True,
            unique_fields=["source", "external_id"], update_fields=["verdict"],
        )
        CFProfile.objects.filter(pk=profile.pk).update(**_keep(CFProfile, {
            "rating": info.get("rating"), "max_rating": info.get("maxRating"),
            "rating_history": history, "last_synced_at": timezone.now(),
            "is_syncing": False, "refresh_requested_at": None,
        }))
        return canonical, len(rows)
    except Exception:
        CFProfile.objects.filter(pk=profile.pk).update(**_keep(CFProfile, {"is_syncing": False}))
        raise


class Command(BaseCommand):
    help = "Sync Codeforces data (problemset + due handles) into our tables."

    def add_arguments(self, parser):
        parser.add_argument("--handle", help="sync only this handle, now")
        parser.add_argument("--max", type=int, default=5, help="max handles per run")
        parser.add_argument("--stale-hours", type=int, default=6)
        parser.add_argument("--problems", action="store_true", help="refresh the problemset now")

    def handle(self, *args, **opts):
        now = timezone.now()
        newest = Problem.objects.aggregate(m=Max("synced_at"))["m"] if "synced_at" in _fields(Problem) else None
        if opts["problems"] or not Problem.objects.exists() or (newest and now - newest > PROBLEMSET_MAX_AGE):
            try:
                self.stdout.write(f"problemset: {sync_problemset(now)} problems")
            except (cf_api.CodeforcesError, OSError, ValueError) as e:
                self.stderr.write(f"problemset failed: {e}")

        handles = [opts["handle"]] if opts["handle"] else due_handles(opts["stale_hours"], opts["max"])
        source = _source_value()
        for h in handles:
            try:
                canonical, n = sync_handle(h, source)
                self.stdout.write(f"synced {canonical}: {n} submissions")
            except cf_api.CodeforcesError as e:
                self.stderr.write(f"{h}: Codeforces said: {e}")
            except (OSError, ValueError) as e:  # network error / bad JSON: try next run
                self.stderr.write(f"{h}: {e}")
        if not handles:
            self.stdout.write("nothing due")
