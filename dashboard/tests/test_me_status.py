"""Live 'Analysing' page: /me/status/ (queued -> fetching -> ready)."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from codeforces.models import CFProfile

User = get_user_model()


class MeStatusTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(email="s@example.com", cf_handle="Tourist", cf_verified=True)
        self.client.force_login(self.user)

    def state(self):
        res = self.client.get(reverse("me_status"))
        self.assertEqual(res.status_code, 200)
        return res.json()["state"]

    def test_queued_without_profile(self):
        self.assertEqual(self.state(), "queued")

    def test_fetching_while_first_sync_runs(self):
        CFProfile.objects.create(handle="tourist")
        self.assertEqual(self.state(), "fetching")

    def test_ready_after_sync(self):
        CFProfile.objects.create(handle="tourist", last_synced_at=timezone.now())
        self.assertEqual(self.state(), "ready")

    def test_no_handle(self):
        self.user.cf_verified = False
        self.user.save()
        self.assertEqual(self.state(), "no_handle")

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("me_status")).status_code, 302)
