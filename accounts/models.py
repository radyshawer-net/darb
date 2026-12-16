"""
Table 1: users (custom, email-based)  +  Table 2: handle_verifications.

The custom User model MUST exist before the first `migrate` (Django cannot swap the
user model afterwards without pain) — that is why it is the first thing we built.
"""
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone


class Role(models.TextChoices):
    STUDENT = "student", "Student"
    COACH = "coach", "Coach"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).lower()  # one canonical form: all lowercase
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()  # students/coaches log in without a password
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not password:
            raise ValueError("A superuser needs a password to log in to the admin site.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT)
    # Filled only after the compile-error check succeeds (see HandleVerification).
    cf_handle = models.CharField(max_length=24, blank=True, default="")
    cf_verified = models.BooleanField(default=False)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)  # may open /admin/
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(role__in=[Role.STUDENT, Role.COACH]), name="user_role_valid"
            ),
            # a verified account must have a handle
            models.CheckConstraint(
                condition=Q(cf_verified=False) | ~Q(cf_handle=""),
                name="user_verified_needs_handle",
            ),
            # one Codeforces handle can be linked to ONE verified account (case-insensitive)
            models.UniqueConstraint(
                Lower("cf_handle"),
                condition=Q(cf_verified=True),
                name="uniq_verified_cf_handle_ci",
            ),
        ]

    def __str__(self) -> str:
        return self.email

    @property
    def is_coach(self) -> bool:
        return self.role == Role.COACH

    @property
    def is_student(self) -> bool:
        return self.role == Role.STUDENT


class HandleVerification(models.Model):
    """One attempt to prove 'this Codeforces handle is mine'.

    The student submits a solution that fails to compile on `problem_key` within the
    time window; we then look for it in `user.status` (see accounts/verification.py).
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        VERIFIED = "verified", "Verified"
        EXPIRED = "expired", "Expired"
        CANCELLED = "cancelled", "Cancelled"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="handle_verifications"
    )
    handle = models.CharField(max_length=24)
    problem_key = models.CharField(max_length=16)
    started_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)

    class Meta:
        constraints = [
            # "only one active attempt per user at a time" — enforced by PostgreSQL itself,
            # so even two simultaneous requests cannot create two pending attempts.
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(status="pending"),
                name="one_pending_verification_per_user",
            ),
        ]
        indexes = [models.Index(fields=["user", "-started_at"])]

    def __str__(self) -> str:
        return f"{self.user_id}:{self.handle}:{self.problem_key}:{self.status}"

    @property
    def expires_at(self):
        return self.started_at + timedelta(minutes=settings.VERIFICATION_WINDOW_MINUTES)

    def is_expired(self, now=None) -> bool:
        return (now or timezone.now()) >= self.expires_at
