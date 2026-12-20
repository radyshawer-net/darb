"""Handle linking with a fake Codeforces. Needs the database:

    docker compose -f deploy/docker-compose.yml exec web python manage.py test accounts
"""
import time
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import HandleVerification
from codeforces.cf_api import CodeforcesError

User = get_user_model()


def fake_cf(ce_on=None, known=("Tourist_X",)):
    """ce_on: problem key that has a fresh COMPILATION_ERROR in user.status."""
    def call(method, **params):
        if method == "user.info":
            for h in known:
                if h.lower() == params["handles"].lower():
                    return [{"handle": h}]
            raise CodeforcesError("handles: User with handle %s not found" % params["handles"])
        if method == "user.status":
            if not ce_on:
                return []
            contest, index = ce_on[:-1], ce_on[-1]
            return [{"problem": {"contestId": int(contest), "index": index},
                     "verdict": "COMPILATION_ERROR", "creationTimeSeconds": int(time.time())}]
        raise AssertionError(method)
    return call


class HandleLinkTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(email="s@example.com")
        self.client.force_login(self.user)

    def start(self, handle="tourist_x"):
        return self.client.post(reverse("handle_start"), {"action": "start", "handle": handle})

    @patch("codeforces.cf_api.call", side_effect=fake_cf())
    def test_unknown_handle(self, _):
        r = self.start("nobody_here")
        self.assertEqual(r.status_code, 400)
        self.assertFalse(HandleVerification.objects.exists())

    @patch("codeforces.cf_api.call", side_effect=fake_cf())
    def test_bad_format(self, _):
        self.assertEqual(self.start("a b").status_code, 400)

    @patch("codeforces.cf_api.call", side_effect=fake_cf())
    def test_start_opens_attempt_with_canonical_handle(self, _):
        self.assertRedirects(self.start(), reverse("handle_start"), fetch_redirect_response=False)
        attempt = HandleVerification.objects.get(user=self.user)
        self.assertEqual(attempt.handle, "Tourist_X")
        self.assertEqual(attempt.status, "pending")
        page = self.client.get(reverse("handle_start"))
        self.assertContains(page, attempt.problem_key)

    def test_verify_success_links_handle_and_follows_safe_next(self):
        with patch("codeforces.cf_api.call", side_effect=fake_cf()):
            self.client.get(reverse("handle_start") + "?next=/join/abc/")
            self.start()
        key = HandleVerification.objects.get(user=self.user).problem_key
        with patch("codeforces.cf_api.call", side_effect=fake_cf(ce_on=key)):
            r = self.client.post(reverse("handle_verify"))
        self.assertRedirects(r, "/join/abc/", fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertTrue(self.user.cf_verified)
        self.assertEqual(self.user.cf_handle, "Tourist_X")

    def test_change_handle_keeps_groups(self):
        from groups.models import Group, GroupMember
        from accounts.models import Role
        self.user.cf_handle, self.user.cf_verified = "Old_One", True
        self.user.save()
        coach = User.objects.create(email="c@example.com", role=Role.COACH)
        group = Group.objects.create(coach=coach, name="G")
        GroupMember.objects.create(group=group, user=self.user, handle="Old_One")
        page = self.client.get(reverse("handle_start"))
        self.assertContains(page, "Old_One")
        with patch("codeforces.cf_api.call", side_effect=fake_cf()):
            self.start()
        self.user.refresh_from_db()
        self.assertEqual(self.user.cf_handle, "Old_One")  # unchanged until verified
        key = HandleVerification.objects.get(user=self.user, status="pending").problem_key
        with patch("codeforces.cf_api.call", side_effect=fake_cf(ce_on=key)):
            self.client.post(reverse("handle_verify"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.cf_handle, "Tourist_X")
        self.assertEqual(GroupMember.objects.get(group=group, user=self.user).handle, "Tourist_X")

    @patch("codeforces.cf_api.call", side_effect=fake_cf())
    def test_same_handle_is_refused(self, _):
        self.user.cf_handle, self.user.cf_verified = "Tourist_X", True
        self.user.save()
        r = self.start("tourist_x")
        self.assertEqual(r.status_code, 400)
        self.assertFalse(HandleVerification.objects.exists())

    def test_verify_without_compile_error_stays_pending(self):
        with patch("codeforces.cf_api.call", side_effect=fake_cf()):
            self.start()
            self.client.post(reverse("handle_verify"))
        self.user.refresh_from_db()
        self.assertFalse(self.user.cf_verified)
        self.assertEqual(HandleVerification.objects.get(user=self.user).status, "pending")

    @patch("codeforces.cf_api.call", side_effect=fake_cf())
    def test_handle_taken_by_other_user(self, _):
        User.objects.create(email="other@example.com", cf_handle="tourist_x", cf_verified=True)
        self.assertEqual(self.start().status_code, 400)

    def test_external_next_is_ignored(self):
        with patch("codeforces.cf_api.call", side_effect=fake_cf()):
            self.client.get(reverse("handle_start") + "?next=https://evil.example/")
            self.start()
        key = HandleVerification.objects.get(user=self.user).problem_key
        with patch("codeforces.cf_api.call", side_effect=fake_cf(ce_on=key)):
            r = self.client.post(reverse("handle_verify"))
        self.assertRedirects(r, reverse("me"), fetch_redirect_response=False)

    @patch("codeforces.cf_api.call", side_effect=fake_cf())
    def test_cancel(self, _):
        self.start()
        self.client.post(reverse("handle_start"), {"action": "cancel"})
        self.assertEqual(HandleVerification.objects.get(user=self.user).status, "cancelled")
