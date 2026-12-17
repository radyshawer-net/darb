from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from accounts.models import HandleVerification, Role, User

from .helpers import make_user


class UserManagerTests(TestCase):
    def test_email_is_lowercased_and_password_is_unusable(self):
        user = User.objects.create_user("Student@Example.COM")
        self.assertEqual(user.email, "student@example.com")
        self.assertFalse(user.has_usable_password())  # nobody has a password on our side

    def test_defaults(self):
        user = make_user()
        self.assertEqual(user.role, Role.STUDENT)
        self.assertTrue(user.is_student)
        self.assertFalse(user.is_coach)
        self.assertFalse(user.cf_verified)
        self.assertEqual(user.cf_handle, "")
        self.assertFalse(user.is_staff)

    def test_coach_role(self):
        self.assertTrue(make_user(role=Role.COACH).is_coach)

    def test_email_is_required(self):
        with self.assertRaises(ValueError):
            User.objects.create_user("")

    def test_superuser_needs_a_password_and_gets_staff_flags(self):
        with self.assertRaises(ValueError):
            User.objects.create_superuser("root@example.com")
        root = User.objects.create_superuser("root@example.com", "a-long-Password-123")
        self.assertTrue(root.is_staff and root.is_superuser)
        self.assertTrue(root.check_password("a-long-Password-123"))


class UserConstraintTests(TestCase):
    """These rules are enforced by PostgreSQL itself, not only by Python code."""

    def test_role_must_be_student_or_coach(self):
        user = make_user()
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.filter(pk=user.pk).update(role="admin")

    def test_verified_account_needs_a_handle(self):
        user = make_user()
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.filter(pk=user.pk).update(cf_verified=True, cf_handle="")

    def test_one_verified_account_per_handle_case_insensitive(self):
        make_user("a@example.com", cf_handle="Tourist", cf_verified=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_user("b@example.com", cf_handle="tourist", cf_verified=True)

    def test_unverified_accounts_may_share_a_handle_text(self):
        make_user("a@example.com", cf_handle="tourist", cf_verified=False)
        make_user("b@example.com", cf_handle="tourist", cf_verified=False)  # no error


class HandleVerificationModelTests(TestCase):
    def test_only_one_pending_attempt_per_user(self):
        user = make_user()
        HandleVerification.objects.create(user=user, handle="alice", problem_key="4A")
        with self.assertRaises(IntegrityError), transaction.atomic():
            HandleVerification.objects.create(user=user, handle="alice", problem_key="71A")

    def test_finished_attempts_do_not_block_a_new_one(self):
        user = make_user()
        HandleVerification.objects.create(user=user, handle="a1b", problem_key="4A", status="expired")
        HandleVerification.objects.create(user=user, handle="a1b", problem_key="4A", status="cancelled")
        HandleVerification.objects.create(user=user, handle="a1b", problem_key="4A")  # pending: fine

    def test_other_users_are_independent(self):
        HandleVerification.objects.create(user=make_user("a@example.com"), handle="aaa", problem_key="4A")
        HandleVerification.objects.create(user=make_user("b@example.com"), handle="bbb", problem_key="4A")

    def test_expiry_uses_the_configured_window(self):
        started = timezone.now()
        attempt = HandleVerification(user=make_user(), handle="aaa", problem_key="4A", started_at=started)
        self.assertEqual(attempt.expires_at, started + timedelta(minutes=5))
        self.assertFalse(attempt.is_expired(started + timedelta(minutes=4, seconds=59)))
        self.assertTrue(attempt.is_expired(started + timedelta(minutes=5)))
