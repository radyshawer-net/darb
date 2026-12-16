"""Small builders shared by the tests of several apps."""
from django.utils import timezone

from accounts.models import Role, User
from codeforces.models import CFProfile


def make_user(email="user@example.com", role=Role.STUDENT, **extra) -> User:
    return User.objects.create_user(email, role=role, **extra)


def make_coach(email="coach@example.com") -> User:
    return make_user(email, role=Role.COACH)


def make_verified_student(email="student@example.com", handle="alice", rating=1200, synced=True) -> User:
    """A student who finished verification, with a CFProfile (synced by default)."""
    user = make_user(email, cf_handle=handle, cf_verified=True)
    CFProfile.objects.create(
        handle=handle,
        rating=rating,
        max_rating=rating,
        last_synced_at=timezone.now() if synced else None,
    )
    return user
