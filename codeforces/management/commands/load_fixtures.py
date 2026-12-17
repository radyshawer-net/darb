"""DEV ONLY: fill the database from Codeforces API files saved by fetch_fixtures.py,
so the dashboard can be seen with real data before `sync_cf` exists.

    python manage.py load_fixtures --dir darb-fixtures --handle ramezkhaled77 --link you@example.com

Reads:  problems.json, users.json, <handle>_status.json, <handle>_rating.json
        (raw API responses {"status": "OK", "result": ...} or just the result).
--link  also marks <handle> as the verified handle of that (local) user.
Refuses to run unless DEBUG is on.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone as dj_tz

from codeforces.models import CFProfile, Problem, Submission


def _read(path: Path):
    if not path.exists():
        raise CommandError(f"Missing file: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "result" in data:
        if data.get("status") != "OK":
            raise CommandError(f"{path.name}: API status is {data.get('status')!r}")
        data = data["result"]
    return data


def _fields(model) -> set[str]:
    return {f.name for f in model._meta.get_fields() if getattr(f, "concrete", False)}


def _keep(model, values: dict) -> dict:
    """Drop keys the model does not have, so this works with small model changes."""
    names = _fields(model)
    return {k: v for k, v in values.items() if k in names}


class Command(BaseCommand):
    help = "DEV ONLY: load Codeforces fixtures (problems + one handle) into the database."

    def add_arguments(self, parser):
        parser.add_argument("--dir", default="darb-fixtures")
        parser.add_argument("--handle", default="ramezkhaled77")
        parser.add_argument("--link", metavar="EMAIL", help="local user to link the handle to")

    @transaction.atomic
    def handle(self, *args, **opts):
        if not settings.DEBUG:
            raise CommandError("load_fixtures is for local development only (DEBUG is off).")

        folder = Path(opts["dir"])
        handle = opts["handle"]
        now = dj_tz.now()

        # ---- problems -------------------------------------------------------
        ps = _read(folder / "problems.json")
        solved = {f"{s['contestId']}{s['index']}": s.get("solvedCount", 0)
                  for s in ps.get("problemStatistics", []) if "contestId" in s}
        rating_nullable = Problem._meta.get_field("rating").null
        rows = []
        for p in ps.get("problems", []):
            if "contestId" not in p:
                continue
            if p.get("rating") is None and not rating_nullable:
                continue
            key = f"{p['contestId']}{p['index']}"
            rows.append(Problem(**_keep(Problem, {
                "problem_key": key, "name": p.get("name", ""), "rating": p.get("rating"),
                "tags": p.get("tags", []), "solved_count": solved.get(key, 0), "synced_at": now,
            })))
        update = [f for f in ("name", "rating", "tags", "solved_count", "synced_at") if f in _fields(Problem)]
        Problem.objects.bulk_create(rows, batch_size=2000, update_conflicts=True,
                                    unique_fields=["problem_key"], update_fields=update)
        self.stdout.write(f"problems: {len(rows)}")

        # ---- profile --------------------------------------------------------
        users = _read(folder / "users.json")
        info = next((u for u in users if u.get("handle", "").lower() == handle.lower()), None)
        if info is None:
            raise CommandError(f"{handle} is not in users.json")
        history_file = folder / f"{handle}_rating.json"
        history = _read(history_file) if history_file.exists() else []
        profile, _ = CFProfile.objects.update_or_create(
            handle=info["handle"],
            defaults=_keep(CFProfile, {
                "rating": info.get("rating"), "max_rating": info.get("maxRating"),
                "rating_history": history, "last_synced_at": now, "is_syncing": False,
            }),
        )
        self.stdout.write(f"profile: {profile.handle} (rating {profile.rating})")

        # ---- submissions ----------------------------------------------------
        source_field = Submission._meta.get_field("source")
        source = "codeforces"
        if source_field.choices:
            values = [c[0] for c in source_field.choices]
            source = next((v for v in values if "cf" in str(v).lower() or "codeforces" in str(v).lower()), values[0])
        subs = _read(folder / f"{handle}_status.json")
        count = 0
        for s in subs:
            p = s.get("problem", {})
            if "contestId" not in p or "id" not in s:
                continue
            Submission.objects.update_or_create(
                source=source, external_id=str(s["id"]),
                defaults=_keep(Submission, {
                    "handle": profile,
                    "problem_key": f"{p['contestId']}{p['index']}",
                    "verdict": s.get("verdict") or "",
                    "created_at": datetime.fromtimestamp(s["creationTimeSeconds"], tz=timezone.utc),
                }),
            )
            count += 1
        self.stdout.write(f"submissions: {count}")

        # ---- link to a local user ------------------------------------------
        if opts["link"]:
            user = get_user_model().objects.filter(email__iexact=opts["link"]).first()
            if user is None:
                raise CommandError(f"No local user with email {opts['link']}")
            user.cf_handle = profile.handle
            user.cf_verified = True
            user.save(update_fields=["cf_handle", "cf_verified"])
            self.stdout.write(f"linked {profile.handle} -> {user.email}")

        self.stdout.write(self.style.SUCCESS("Done. Open /me/"))
