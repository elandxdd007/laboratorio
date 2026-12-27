import unittest

from analyze_selfedits import copy_stats, summarize

PASSAGE = ("The Denver Broncos defeated the Carolina Panthers 24 to 10 to win Super Bowl 50, "
           "which was played at Levi's Stadium in Santa Clara, California.")


class TestCopyStats(unittest.TestCase):
    def test_verbatim_line_is_counted_as_copied(self):
        raw = ("1. The Denver Broncos defeated the Carolina Panthers 24 to 10.\n"
               "2. Santa Clara hosted the championship game of that NFL season.")
        s = copy_stats(raw, PASSAGE)
        self.assertEqual(s["lines"], 2)
        self.assertEqual(s["copied_lines"], 1)
        self.assertAlmostEqual(s["copied_line_share"], 0.5)
        self.assertGreater(s["ngram_overlap"], 0.0)
        self.assertLess(s["ngram_overlap"], 1.0)

    def test_paraphrase_has_no_overlap(self):
        s = copy_stats("- Carolina lost the title game against a team from Colorado.", PASSAGE)
        self.assertEqual(s["copied_lines"], 0)
        self.assertEqual(s["ngram_overlap"], 0.0)

    def test_empty_self_edit(self):
        s = copy_stats("", PASSAGE)
        self.assertEqual((s["lines"], s["copied_line_share"], s["ngram_overlap"]), (0, 0.0, 0.0))

    def test_summarize(self):
        out = summarize([{"lines": 2, "copied_line_share": 1.0, "ngram_overlap": 0.5},
                         {"lines": 4, "copied_line_share": 0.0, "ngram_overlap": 0.0}])
        self.assertEqual(out["n"], 2)
        self.assertAlmostEqual(out["mean_lines"], 3.0)
        self.assertAlmostEqual(out["mean_copied_line_share"], 0.5)
        self.assertEqual(summarize([]), {"n": 0})


if __name__ == "__main__":
    unittest.main()
