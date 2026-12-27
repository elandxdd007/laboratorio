import unittest

from mini_seal import metrics


class TestNormalize(unittest.TestCase):
    def test_lower_punct_articles(self):
        self.assertEqual(metrics.normalize_answer("The  Eiffel Tower!"), "eiffel tower")

    def test_empty(self):
        self.assertEqual(metrics.normalize_answer("  ...  "), "")


class TestScores(unittest.TestCase):
    def test_exact_match_any_gold(self):
        self.assertEqual(metrics.exact_match("Denver Broncos", ["Broncos", "the Denver Broncos"]), 1.0)
        self.assertEqual(metrics.exact_match("Broncos of Denver", ["Denver Broncos"]), 0.0)

    def test_contains_whole_words(self):
        self.assertEqual(metrics.contains_answer("It was in 1998, I think.", ["1998"]), 1.0)
        # "199" must not match inside "1998"
        self.assertEqual(metrics.contains_answer("It was in 1998.", ["199"]), 0.0)

    def test_f1_partial(self):
        f1 = metrics.token_f1("Denver Broncos team", ["Denver Broncos"])
        self.assertAlmostEqual(f1, 0.8)  # precision 2/3, recall 1

    def test_f1_zero(self):
        self.assertEqual(metrics.token_f1("Paris", ["London"]), 0.0)

    def test_aggregate(self):
        agg = metrics.aggregate([metrics.score("a b", ["a b"]), metrics.score("c", ["a b"])])
        self.assertEqual(agg["n"], 2)
        self.assertAlmostEqual(agg["em"], 0.5)
        self.assertAlmostEqual(agg["f1"], 0.5)

    def test_aggregate_empty(self):
        self.assertEqual(metrics.aggregate([])["n"], 0)


if __name__ == "__main__":
    unittest.main()
