"""Tests for the weakness analysis and recommendations.

Run from the repo root:
    py -3.12 -m unittest discover -s analysis/tests -t .
"""

import unittest

from analysis.recommend import recommend
from analysis.weakness import (CORE_PENALTY, REASON_CODES, analyze, estimate_rating, problem_key,
                               summarize_attempts, tag_stats, weakest_tags)


def sub(cid, idx, verdict, t, rating=1200, tags=("dp",)):
    return {"creationTimeSeconds": t, "verdict": verdict,
            "problem": {"contestId": cid, "index": idx, "rating": rating, "tags": list(tags)}}


class ProblemKeyTests(unittest.TestCase):
    def test_normal_problem(self):
        self.assertEqual(problem_key({"contestId": 1520, "index": "D"}), "1520D")

    def test_gym_and_missing_contest_are_skipped(self):
        self.assertIsNone(problem_key({"contestId": 100001, "index": "A"}))
        self.assertIsNone(problem_key({"index": "A"}))


class SummarizeTests(unittest.TestCase):
    def test_counts_wrong_only_before_first_ac(self):
        subs = [sub(1, "A", "WRONG_ANSWER", 1), sub(1, "A", "TIME_LIMIT_EXCEEDED", 2),
                sub(1, "A", "OK", 3), sub(1, "A", "WRONG_ANSWER", 4)]
        att = summarize_attempts(subs)["1A"]
        self.assertTrue(att.solved)
        self.assertEqual(att.wrong, 2)

    def test_newest_first_input_is_handled(self):
        subs = [sub(1, "A", "WRONG_ANSWER", 4), sub(1, "A", "OK", 3), sub(1, "A", "WRONG_ANSWER", 1)]
        self.assertEqual(summarize_attempts(subs)["1A"].wrong, 1)

    def test_compilation_error_is_not_a_wrong_attempt(self):
        # A CE alone says nothing about skill: no attempt at all.
        attempts = summarize_attempts([sub(1, "A", "COMPILATION_ERROR", 1)])
        self.assertNotIn("1A", attempts)


class RatingTests(unittest.TestCase):
    def test_uses_contest_rating_when_present(self):
        self.assertEqual(estimate_rating(1450, {}), 1450)

    def test_unrated_uses_median_of_solved(self):
        att = summarize_attempts([sub(1, "A", "OK", 1, rating=800),
                                  sub(2, "A", "OK", 2, rating=1000),
                                  sub(3, "A", "OK", 3, rating=1200)])
        self.assertEqual(estimate_rating(None, att), 1000)

    def test_unrated_with_nothing_solved_gets_default(self):
        self.assertEqual(estimate_rating(None, {}), 800)


class WeaknessTests(unittest.TestCase):
    def test_failed_tag_ranks_above_solved_tag(self):
        subs = []
        t = 0
        for i in range(4):  # greedy: 4 solved first try
            t += 1
            subs.append(sub(10 + i, "A", "OK", t, tags=("greedy",)))
        for i in range(3):  # dp: 3 tried, 3 wrong each, never solved
            for _ in range(3):
                t += 1
                subs.append(sub(20 + i, "A", "WRONG_ANSWER", t, tags=("dp",)))
        stats = tag_stats(summarize_attempts(subs), rating=1200)
        self.assertGreater(stats["dp"].score, stats["greedy"].score)
        self.assertEqual(stats["dp"].fail_rate, 1.0)
        self.assertEqual(stats["greedy"].score, 0.0)  # 4 solved â‰¥ 3: no penalty

    def test_reasons_are_codes_with_numbers(self):
        subs = []
        t = 0
        for i in range(3):
            for _ in range(3):
                t += 1
                subs.append(sub(20 + i, "A", "WRONG_ANSWER", t, tags=("dp",)))
        reasons = tag_stats(summarize_attempts(subs), rating=1300)["dp"].reasons
        codes = [r["code"] for r in reasons]
        self.assertEqual(codes, ["failed_many", "many_wrong", "core_few_solved"])
        self.assertTrue(all(r["code"] in REASON_CODES for r in reasons))
        self.assertEqual(reasons[0]["failed"], 3)
        self.assertEqual(reasons[0]["attempted"], 3)
        self.assertEqual(reasons[1]["avg_wrong"], 3.0)
        self.assertEqual(reasons[2]["solved"], 0)

    def test_untried_core_tag_reason(self):
        reasons = tag_stats({}, rating=800)["greedy"].reasons
        self.assertEqual(reasons, [{"code": "core_not_practised"}])

    def test_out_of_band_problems_are_ignored(self):
        subs = [sub(1, "A", "WRONG_ANSWER", 1, rating=2400, tags=("fft",))]
        stats = tag_stats(summarize_attempts(subs), rating=1200)
        self.assertEqual(stats["fft"].attempted, 0)

    def test_untouched_core_tag_gets_penalty(self):
        stats = tag_stats({}, rating=1200)
        self.assertEqual(stats["graphs"].score, CORE_PENALTY)

    def test_core_tag_above_reach_gets_no_penalty(self):
        stats = tag_stats({}, rating=800)
        self.assertEqual(stats["binary search"].score, 0.0)   # expected from 1200
        self.assertEqual(stats["greedy"].score, CORE_PENALTY)  # expected from 800

    def test_core_penalty_is_graded_by_solved_count(self):
        subs = [sub(1, "A", "OK", 1, rating=800, tags=("brute force",)),
                sub(2, "A", "OK", 2, rating=800, tags=("brute force",))]
        stats = tag_stats(summarize_attempts(subs), rating=800)
        self.assertAlmostEqual(stats["brute force"].score, round(CORE_PENALTY / 3, 3))

    def test_ties_prefer_more_basic_core_tag(self):
        top = weakest_tags(tag_stats({}, rating=800), top=4)
        self.assertEqual([s.tag for s in top], ["brute force", "greedy", "implementation", "math"])

    def test_weakest_returns_top_n_sorted(self):
        stats = tag_stats({}, rating=1200)
        top = weakest_tags(stats, top=3)
        self.assertEqual(len(top), 3)
        self.assertTrue(all(a.score >= b.score for a, b in zip(top, top[1:])))


class RecommendTests(unittest.TestCase):
    def setUp(self):
        self.problemset = {
            "problems": [
                {"contestId": 50, "index": "A", "rating": 1300, "tags": ["dp"], "name": "Easy DP"},
                {"contestId": 51, "index": "A", "rating": 1400, "tags": ["dp"], "name": "Popular DP"},
                {"contestId": 52, "index": "A", "rating": 1700, "tags": ["dp"], "name": "Too hard"},
                {"contestId": 53, "index": "A", "tags": ["dp"], "name": "Unrated"},
                {"contestId": 100500, "index": "A", "rating": 1300, "tags": ["dp"], "name": "Gym"},
                {"contestId": 54, "index": "A", "rating": 1300, "tags": ["dp"], "name": "Already solved"},
                {"contestId": 55, "index": "A", "rating": 1300, "tags": ["greedy"], "name": "Other tag"},
            ],
            "problemStatistics": [
                {"contestId": 50, "index": "A", "solvedCount": 100},
                {"contestId": 51, "index": "A", "solvedCount": 9000},
            ],
        }
        self.weak = [tag_stats({}, 1200)["dp"]]

    def test_filters_and_order(self):
        recs = recommend(self.problemset, self.weak, solved_keys={"54A"}, rating=1250)
        keys = [r.key for r in recs]
        self.assertEqual(keys, ["51A", "50A"])  # popular first; hard/unrated/gym/solved/other-tag gone
        self.assertTrue(recs[0].url.endswith("/problemset/problem/51/A"))


class AnalyzeTests(unittest.TestCase):
    def test_end_to_end_shape(self):
        result = analyze([sub(1, "A", "OK", 1)], user_rating=None)
        self.assertIn("1A", result["solved_keys"])
        self.assertLessEqual(len(result["weakest"]), 3)


if __name__ == "__main__":
    unittest.main()
