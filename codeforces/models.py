"""
Tables 3–5: cf_profiles, submissions, problems.

All Codeforces data is stored here ONCE and shared: the student's dashboard and the coach's
table read the same rows. Web pages only ever read these tables — they never call
Codeforces — so the site stays fast even when Codeforces is slow or down.
"""
from datetime import timedelta

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.indexes import GinIndex
from django.db import models
from django.db.models import F, Q
from django.utils import timezone


class CFProfileQuerySet(models.QuerySet):
    def waiting(self):
        """Somebody is waiting: never synced yet, or 'refresh' was pressed after the last sync."""
        return self.filter(
            Q(last_synced_at__isnull=True) | Q(refresh_requested_at__gt=F("last_synced_at"))
        )

    def stale(self, now=None):
        cutoff = (now or timezone.now()) - timedelta(minutes=settings.AUTO_SYNC_INTERVAL_MINUTES)
        return self.filter(last_synced_at__lt=cutoff)

    def due_for_sync(self, now=None, only_handles=None) -> list[str]:
        """Handles the worker should sync now, most urgent first:
        people who are waiting, then the least recently synced."""
        base = self if only_handles is None else self.filter(handle__in=only_handles)
        waiting = list(
            base.waiting()
            .order_by(F("refresh_requested_at").asc(nulls_last=True), "handle")
            .values_list("handle", flat=True)
        )
        seen = set(waiting)
        stale = [
            handle
            for handle in base.stale(now).order_by("last_synced_at").values_list("handle", flat=True)
            if handle not in seen
        ]
        return waiting + stale


class CFProfile(models.Model):
    handle = models.CharField(max_length=24, primary_key=True)  # canonical case from Codeforces
    rating = models.IntegerField(null=True, blank=True)  # None = unrated
    max_rating = models.IntegerField(null=True, blank=True)
    # Set to the moment a sync STARTED, so a refresh pressed during a sync is not lost.
    last_synced_at = models.DateTimeField(null=True, blank=True)
    # The "queue": set by POST /api/me/refresh/, consumed by `manage.py cf_sync`.
    refresh_requested_at = models.DateTimeField(null=True, blank=True)
    # [{"contest_id", "contest_name", "time", "old_rating", "new_rating", "rank"}, ...]
    # (kept here as JSON instead of an 8th table; it is always read and written as a whole)
    rating_history = models.JSONField(default=list, blank=True)

    objects = CFProfileQuerySet.as_manager()

    def __str__(self) -> str:
        return self.handle

    @property
    def is_syncing(self) -> bool:
        """True while the first analysis (or a requested refresh) is still pending."""
        if self.last_synced_at is None:
            return True
        return bool(self.refresh_requested_at and self.refresh_requested_at > self.last_synced_at)


class Problem(models.Model):
    problem_key = models.CharField(max_length=16, primary_key=True)  # "1520A"
    name = models.CharField(max_length=255)
    rating = models.IntegerField(null=True, blank=True, db_index=True)  # None = unrated
    tags = ArrayField(models.CharField(max_length=64), default=list, blank=True)
    solved_count = models.PositiveIntegerField(default=0)
    # When this row was last refreshed from Codeforces (the bank is pulled once a day).
    synced_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [GinIndex(fields=["tags"], name="problem_tags_gin")]

    def __str__(self) -> str:
        return f"{self.problem_key} {self.name}"


class Submission(models.Model):
    SOURCE_CODEFORCES = "codeforces"

    handle = models.ForeignKey(CFProfile, on_delete=models.CASCADE, related_name="submissions")
    # (source, external_id) is the natural key: it makes syncing idempotent (running it twice
    # never duplicates rows) and leaves room for future sources such as vjudge.
    source = models.CharField(max_length=20, default=SOURCE_CODEFORCES)
    external_id = models.BigIntegerField()
    problem_key = models.CharField(max_length=16)
    verdict = models.CharField(max_length=40)  # exactly Codeforces' word: OK, WRONG_ANSWER, ...
    created_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["source", "external_id"], name="uniq_submission_per_source"),
        ]
        indexes = [
            models.Index(fields=["handle", "-created_at"]),
            models.Index(fields=["handle", "problem_key"]),
        ]

    def __str__(self) -> str:
        return f"{self.handle_id} {self.problem_key} {self.verdict}"
