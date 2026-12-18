"""Tables 6–7: groups and group_members."""
import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone


def generate_invite_code() -> str:
    # 32 random bytes -> 43 URL-safe characters (the rule asks for at least 32).
    # `secrets` is the cryptographically secure generator; never use `random` for this.
    return secrets.token_urlsafe(32)


class Group(models.Model):
    coach = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="coached_groups"
    )
    name = models.CharField(max_length=100)
    invite_code = models.CharField(
        max_length=64, unique=True, default=generate_invite_code, editable=False
    )
    created_at = models.DateTimeField(default=timezone.now)
    accepting_members = models.BooleanField(default=True)  # False: the invite link refuses new students
    max_members = models.PositiveIntegerField(null=True, blank=True)  # None: no limit
    require_approval = models.BooleanField(default=False)  # True: the coach approves each request

    def __str__(self) -> str:
        return self.name


class GroupMember(models.Model):
    class Status(models.TextChoices):
        APPROVED = "approved", "approved"
        PENDING = "pending", "pending"  # waiting for the coach; hidden from all group data

    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="group_memberships"
    )
    # Snapshot of the verified Codeforces handle at the moment the student joined.
    handle = models.CharField(max_length=24)
    joined_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.APPROVED)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["group", "user"], name="uniq_member_per_group"),
        ]

    def __str__(self) -> str:
        return f"{self.handle} in {self.group_id}"
