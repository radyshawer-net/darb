"""Renders templates/dashboard/me.html with fake data (no database needed).

Run:  python manage.py test dashboard
"""
from django.template.loader import render_to_string
from django.test import SimpleTestCase
from django.utils import translation

from analysis.recommend import Recommendation
from analysis.service import StudentAnalysis
from analysis.weakness import TagStats


def _analysis(with_topics=True):
    weak = TagStats(tag="binary search", attempted=5, failed=3, is_core=True)
    weak.reasons = [{"code": "failed_many", "failed": 3, "attempted": 5}]
    rec = Recommendation(
        key="1520A", name="Do Not Be Distracted!", rating=900, tags=("implementation",),
        solved_count=40000, for_tag="binary search",
        url="https://codeforces.com/problemset/problem/1520/A",
    )
    return StudentAnalysis(
        handle="ramezkhaled77", rating=1100, is_rated=True, solved_count=42,
        weakest=[weak] if with_topics else [], recommendations=[rec] if with_topics else [],
        chart={"labels": ["binary search"], "solved": [2], "failed": [3]},
    )


class MeTemplateTests(SimpleTestCase):
    def setUp(self):
        translation.activate("ar")

    def render(self, **ctx):
        return render_to_string("dashboard/me.html", ctx)

    def test_full_dashboard(self):
        html = self.render(needs_handle=False, analysis=_analysis())
        self.assertIn("ramezkhaled77", html)
        self.assertIn("https://codeforces.com/problemset/problem/1520/A", html)
        self.assertIn("binary search", html)
        self.assertIn("weakness-chart-data", html)
        self.assertIn("فشلت في 3 من 5", html)  # reason partial rendered

    def test_topics_pairs_each_tag_with_its_problems(self):
        topics = _analysis().topics
        self.assertEqual(len(topics), 1)
        self.assertEqual(topics[0][0].tag, "binary search")
        self.assertEqual(topics[0][1][0].key, "1520A")

    def test_no_topics_message(self):
        html = self.render(needs_handle=False, analysis=_analysis(with_topics=False))
        self.assertIn("محاولاتك في مستواك قليلة", html)

    def test_needs_handle(self):
        html = self.render(needs_handle=True)
        self.assertIn("/handle/start/", html)

    def test_syncing_refreshes(self):
        html = self.render(needs_handle=False, analysis=None)
        self.assertIn('http-equiv="refresh"', html)
