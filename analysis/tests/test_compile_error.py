from django.test import SimpleTestCase

from analysis.weakness import analyze, summarize_attempts

PROBLEM = {"contestId": 231, "index": "A", "rating": 800,
           "tags": ["brute force", "greedy"]}


def sub(verdict, t):
    return {"problem": PROBLEM, "verdict": verdict, "creationTimeSeconds": t}


class CompileErrorTests(SimpleTestCase):
    def test_compile_error_alone_is_not_an_attempt(self):
        self.assertEqual(summarize_attempts([sub("COMPILATION_ERROR", 1)]), {})

    def test_compile_error_does_not_count_as_failed_topic(self):
        stats = analyze([sub("COMPILATION_ERROR", 1)], user_rating=None)["stats"]
        self.assertEqual(stats["greedy"].failed, 0)
        self.assertEqual(stats["brute force"].attempted, 0)

    def test_wrong_answer_after_compile_error_still_counts(self):
        att = summarize_attempts([sub("COMPILATION_ERROR", 1),
                                  sub("WRONG_ANSWER", 2)])["231A"]
        self.assertFalse(att.solved)
        self.assertEqual(att.wrong, 1)

    def test_solved_after_compile_error(self):
        att = summarize_attempts([sub("COMPILATION_ERROR", 1),
                                  sub("OK", 2)])["231A"]
        self.assertTrue(att.solved)
        self.assertEqual(att.wrong, 0)
