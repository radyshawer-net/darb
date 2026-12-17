"""Tests for analysis/adapters.py (no database needed).

Run from the repo root:
    py -3.12 -m unittest discover -s analysis/tests -t .
"""

import unittest
from datetime import datetime, timezone

from analysis.adapters import (chart_data, problem_dict, problemset_dict,
                               split_problem_key, submission_dicts)
from analysis.recommend import recommend
from analysis.weakness import analyze, tag_stats

T0 = datetime(2026, 12, 1, tzinfo=timezone.utc)


class SplitKeyTests(unittest.TestCase):
    def test_simple_and_sub_index(self):
        self.assertEqual(split_problem_key("1520A"), (1520, "A"))
        self.assertEqual(split_problem_key("1906B1"), (1906, "B1"))

    def test_bad_keys(self):
        self.assertIsNone(split_problem_key(""))
        self.assertIsNone(split_problem_key("A1520"))
        self.assertIsNone(split_problem_key("1520"))


class SubmissionDictTests(unittest.TestCase):
    def test_shape_and_unknown_problem(self):
        problems = {"1A": problem_dict("1A", "Theatre", 1000, ["math"])}
        rows = [("1A", "OK", T0), ("2B", "WRONG_ANSWER", T0), ("bad", "OK", T0)]
        subs = submission_dicts(rows, problems)
        self.assertEqual(len(subs), 2)  # bad key dropped
        self.assertEqual(subs[0]["problem"]["tags"], ["math"])
        self.assertEqual(subs[1]["problem"]["contestId"], 2)
        self.assertIsNone(subs[1]["problem"]["rating"])  # not in bank: kept, no rating
        self.assertEqual(subs[0]["creationTimeSeconds"], int(T0.timestamp()))

    def test_end_to_end_with_analyze_and_recommend(self):
        problems = {"10A": problem_dict("10A", "X", 800, ["greedy"])}
        subs = submission_dicts([("10A", "OK", T0)], problems)
        result = analyze(subs, user_rating=None)
        self.assertIn("10A", result["solved_keys"])
        bank = problemset_dict([("20A", "Y", 800, ["sortings"], 500),
                                ("10A", "X", 800, ["greedy"], 900)])
        recs = recommend(bank, result["weakest"], result["solved_keys"], result["rating"])
        self.assertNotIn("10A", [r.key for r in recs])  # solved is never recommended


class ProblemsetDictTests(unittest.TestCase):
    def test_stats_aligned(self):
        bank = problemset_dict([("1A", "a", 800, ["math"], 7), ("bad", "b", 800, [], 1)])
        self.assertEqual(len(bank["problems"]), 1)
        self.assertEqual(bank["problemStatistics"][0]["solvedCount"], 7)


class ChartTests(unittest.TestCase):
    def test_only_worked_tags_most_first(self):
        stats = tag_stats({}, rating=1200)
        stats["dp"].failed = 3
        stats["math"].solved_all_levels = 5
        data = chart_data(stats)
        self.assertEqual(data["labels"], ["math", "dp"])
        self.assertEqual(data["solved"], [5, 0])
        self.assertEqual(data["failed"], [0, 3])


if __name__ == "__main__":
    unittest.main()
