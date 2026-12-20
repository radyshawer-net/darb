"""AI hints and lesson plan. The API is always mocked: no real requests in tests."""
from types import SimpleNamespace
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Role
from codeforces.models import Problem
from groups.models import Group, GroupMember

User = get_user_model()
JSON = {"HTTP_ACCEPT": "application/json"}


def api_answer(text):
    res = mock.Mock()
    res.raise_for_status.return_value = None
    res.json.return_value = {"choices": [{"message": {"content": text}}]}
    return res


def student_analysis(keys=("4A",)):
    return SimpleNamespace(recommendations=[SimpleNamespace(key=k) for k in keys],
                           rating=900, syncing=False, weakest=[SimpleNamespace(tag="greedy")])


@override_settings(AI_API_KEY="test-key", AI_BASE_URL="https://ai.example/v1")
class AIHintTests(TestCase):
    def setUp(self):
        cache.clear()
        Problem.objects.create(problem_key="4A", name="Watermelon", rating=800, tags=["math"])
        self.user = User.objects.create(email="s@example.com", cf_handle="tourist", cf_verified=True)
        self.client.force_login(self.user)
        self.url = reverse("ai_hint", args=["4A", 1])
        patcher = mock.patch("dashboard.ai_views.get_student_analysis", return_value=student_analysis())
        patcher.start()
        self.addCleanup(patcher.stop)

    @mock.patch("analysis.ai.requests.post")
    def test_hint_and_cache(self, post):
        post.return_value = api_answer("<think>x</think>**Think** about parity.")
        res = self.client.post(self.url, **JSON)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["text"], "Think about parity.")
        self.client.post(self.url, **JSON)
        self.assertEqual(post.call_count, 1)  # second time from the cache
        sent = post.call_args.kwargs["json"]["messages"][1]["content"]
        self.assertIn("Watermelon", sent)
        self.assertNotIn("tourist", sent)     # no handle or email goes to the API
        self.assertNotIn("s@example.com", sent)

    @mock.patch("analysis.ai.requests.post")
    def test_unsure_answer(self, post):
        post.return_value = api_answer("UNSURE")
        res = self.client.post(self.url, **JSON)
        self.assertIn("Codeforces", res.json()["text"])

    @mock.patch("analysis.ai.requests.post", side_effect=__import__("requests").Timeout())
    def test_api_failure_is_calm(self, post):
        res = self.client.post(self.url, **JSON)
        self.assertEqual(res.status_code, 503)
        self.assertIn("error", res.json())

    def test_only_suggested_problems(self):
        Problem.objects.create(problem_key="1A", name="Theatre Square", rating=1000, tags=["math"])
        res = self.client.post(reverse("ai_hint", args=["1A", 1]), **JSON)
        self.assertEqual(res.status_code, 404)

    def test_bad_level(self):
        self.assertEqual(self.client.post(reverse("ai_hint", args=["4A", 4]), **JSON).status_code, 404)

    def test_get_not_allowed(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.post(self.url).status_code, 302)

    @override_settings(AI_API_KEY="")
    def test_hidden_without_key(self):
        self.assertEqual(self.client.post(self.url, **JSON).status_code, 404)


@override_settings(AI_API_KEY="test-key", AI_BASE_URL="https://ai.example/v1")
class AILessonPlanTests(TestCase):
    def setUp(self):
        cache.clear()
        Problem.objects.create(problem_key="545C", name="Woodcutters", rating=900, tags=["greedy"])
        self.coach = User.objects.create(email="c@example.com", role=Role.COACH)
        self.other = User.objects.create(email="o@example.com", role=Role.COACH)
        student = User.objects.create(email="s@example.com", cf_handle="tourist", cf_verified=True)
        self.group = Group.objects.create(coach=self.coach, name="G")
        GroupMember.objects.create(group=self.group, user=student, handle="tourist")
        self.url = reverse("ai_lesson_plan", args=[self.group.pk])
        patcher = mock.patch("dashboard.ai_views.get_student_analysis", return_value=student_analysis())
        patcher.start()
        self.addCleanup(patcher.stop)

    @mock.patch("analysis.ai.requests.post")
    def test_plan(self, post):
        post.return_value = api_answer("Warm-up (10 min): Woodcutters 545C")
        self.client.force_login(self.coach)
        res = self.client.post(self.url, **JSON)
        self.assertEqual(res.status_code, 200)
        self.assertIn("Woodcutters", res.json()["text"])
        sent = post.call_args.kwargs["json"]["messages"][1]["content"]
        self.assertIn("greedy", sent)
        self.assertNotIn("tourist", sent)

    @mock.patch("analysis.ai.requests.post")
    def test_plan_splits_problems_and_uses_page_language_labels(self, post):
        for i in range(2, 10):
            Problem.objects.create(problem_key=f"{i}00A", name=f"P{i}", rating=900, tags=["greedy"])
        post.return_value = api_answer("تسخين (10 دقايق): P2")
        self.client.force_login(self.coach)
        self.client.post(self.url, HTTP_ACCEPT_LANGUAGE="ar", **JSON)
        messages = post.call_args.kwargs["json"]["messages"]
        self.assertIn("تسخين (10 دقايق)", messages[0]["content"])
        sent = messages[1]["content"]
        for name in ["Woodcutters", *[f"P{i}" for i in range(2, 10)]]:
            self.assertLessEqual(sent.count(f"{name} ("), 1, name)

    def test_other_coach_gets_404(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(self.url, **JSON).status_code, 404)
