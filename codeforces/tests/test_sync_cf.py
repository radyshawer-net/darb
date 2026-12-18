"""sync_cf with a fake Codeforces (no network). Needs the database:

    docker compose -f deploy/docker-compose.yml exec web python manage.py test codeforces
"""
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from codeforces.models import CFProfile, Problem, Submission

FAKE = {
    "problemset.problems": {
        "problems": [
            {"contestId": 4, "index": "A", "name": "Watermelon", "rating": 800, "tags": ["math", "brute force"]},
            {"contestId": 1, "index": "A", "name": "Theatre Square", "rating": 1000, "tags": ["math"]},
        ],
        "problemStatistics": [
            {"contestId": 4, "index": "A", "solvedCount": 700000},
            {"contestId": 1, "index": "A", "solvedCount": 300000},
        ],
    },
    "user.info": [{"handle": "Student_One", "rating": 900, "maxRating": 950}],
    "user.rating": [],
    "user.status": [
        {"id": 11, "problem": {"contestId": 4, "index": "A"}, "verdict": "WRONG_ANSWER", "creationTimeSeconds": 1700000000},
        {"id": 12, "problem": {"contestId": 4, "index": "A"}, "verdict": "OK", "creationTimeSeconds": 1700000100},
    ],
}


def fake_call(method, **params):
    return FAKE[method]


@patch("codeforces.cf_api.call", side_effect=fake_call)
class SyncCfTests(TestCase):
    def setUp(self):
        get_user_model().objects.create(email="s@example.com", cf_handle="student_one", cf_verified=True)

    def run_sync(self, *args):
        out = StringIO()
        call_command("sync_cf", *args, stdout=out, stderr=StringIO())
        return out.getvalue()

    def test_first_run_loads_problems_and_new_handle(self, _):
        out = self.run_sync()
        self.assertIn("problemset: 2 problems", out)
        self.assertEqual(Problem.objects.get(problem_key="4A").solved_count, 700000)
        profile = CFProfile.objects.get(handle="Student_One")  # canonical case from Codeforces
        self.assertEqual(profile.rating, 900)
        self.assertIsNotNone(profile.last_synced_at)
        self.assertEqual(Submission.objects.filter(handle=profile).count(), 2)

    def test_second_run_has_nothing_due_and_no_duplicates(self, _):
        self.run_sync()
        out = self.run_sync()
        self.assertIn("nothing due", out)
        self.assertEqual(Submission.objects.count(), 2)

    def test_single_handle(self, mocked):
        out = self.run_sync("--handle", "student_one")
        self.assertIn("synced Student_One: 2 submissions", out)
