"""summarize_group is a pure function: no database needed."""
from datetime import timedelta
from types import SimpleNamespace

from django.test import SimpleTestCase
from django.utils import timezone

from groups.views import summarize_group


def analysis(rating, tags, syncing=False):
    return SimpleNamespace(rating=rating, syncing=syncing, weakest=[SimpleNamespace(tag=t) for t in tags])


class SummarizeGroupTests(SimpleTestCase):
    def test_common_topics_and_suggestion(self):
        now = timezone.now()
        rows = [
            {"analysis": analysis(800, ["greedy", "math"]), "solved_week": 3, "last_active": now},
            {"analysis": analysis(900, ["greedy", "sortings"]), "solved_week": 0, "last_active": now - timedelta(days=9)},
            {"analysis": analysis(1000, ["math", "greedy"]), "solved_week": 2, "last_active": None},
            {"analysis": None, "solved_week": 0, "last_active": None},  # not synced yet
        ]
        s = summarize_group(rows)
        self.assertEqual(s["total"], 4)
        self.assertEqual(s["common"][0]["tag"], "greedy")
        self.assertEqual(s["common"][0]["count"], 3)
        self.assertEqual(s["common"][0]["pct"], 75)
        self.assertEqual(s["common"][0]["x_end"], 25)
        self.assertEqual(s["suggestion"], {"tag": "greedy", "count": 3, "lo": 900, "hi": 1100})
        self.assertEqual(s["solved_week"], 5)
        self.assertEqual(s["active_week"], 1)

    def test_empty_group(self):
        s = summarize_group([])
        self.assertEqual(s["common"], [])
        self.assertIsNone(s["suggestion"])
