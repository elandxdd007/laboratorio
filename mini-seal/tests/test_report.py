import json
import tempfile
import unittest
from pathlib import Path

import make_report


def _q(qid, em, contains, f1):
    return {"id": qid, "question": "q?", "answers": ["x"], "prediction": "x", "em": em, "contains": contains, "f1": f1}


def _result(condition, passages, epochs=10, clip=1.0):
    scores = [s for p in passages for s in p]
    n = len(scores)
    summary = {"n": n, **{m: sum(s[m] for s in scores) / n for m in ("em", "contains", "f1")}}
    return {
        "condition": condition,
        "config": {"model": "Qwen/Tiny", "device": "cpu", "epochs": epochs, "lr": 0.001, "max_grad_norm": clip},
        "total_seconds": 60,
        "summary": summary,
        "passages": [{"passage_id": f"p{i}", "title": "t", "questions": p} for i, p in enumerate(passages)],
    }


A_PASSAGES = [[_q("1", 0, 0, 0.0), _q("2", 0, 0, 0.0)], [_q("3", 1, 1, 1.0)]]
B_PASSAGES = [[_q("1", 1, 1, 1.0), _q("2", 0, 1, 0.5)], [_q("3", 1, 1, 1.0)]]


class TestBootstrap(unittest.TestCase):
    def test_constant_scores_give_point_interval(self):
        groups = [[{"f1": 0.5}], [{"f1": 0.5}, {"f1": 0.5}]]
        self.assertEqual(make_report.bootstrap_ci(groups, "f1", reps=200), (0.5, 0.5))

    def test_interval_contains_mean_and_is_reproducible(self):
        groups = [[{"em": 1.0}], [{"em": 0.0}], [{"em": 1.0}], [{"em": 0.0}, {"em": 0.0}]]
        lo, hi = make_report.bootstrap_ci(groups, "em", reps=500, seed=3)
        self.assertLessEqual(lo, 0.4)
        self.assertGreaterEqual(hi, 0.4)
        self.assertEqual((lo, hi), make_report.bootstrap_ci(groups, "em", reps=500, seed=3))

    def test_empty(self):
        self.assertEqual(make_report.bootstrap_ci([], "f1"), (0.0, 0.0))


class TestPairedDiff(unittest.TestCase):
    def test_diff_on_shared_questions(self):
        d = make_report.paired_diff(_result("B", B_PASSAGES), _result("A", A_PASSAGES), "contains", reps=200)
        self.assertEqual(d["n"], 3)
        self.assertAlmostEqual(d["diff"], 2 / 3)
        self.assertLessEqual(d["lo"], d["diff"])
        self.assertGreaterEqual(d["hi"], d["diff"])

    def test_only_matching_ids_are_compared(self):
        other = _result("A", [[_q("99", 1, 1, 1.0)]])
        self.assertEqual(make_report.paired_diff(_result("B", B_PASSAGES), other, "f1")["n"], 0)


class TestReportFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        (d / "Tiny_A.json").write_text(json.dumps(_result("A", A_PASSAGES)), encoding="utf-8")
        (d / "Tiny_B.json").write_text(json.dumps(_result("B", B_PASSAGES)), encoding="utf-8")
        (d / "Tiny_B_smoke5.json").write_text(json.dumps(_result("B", B_PASSAGES, epochs=5)), encoding="utf-8")
        self.dir = d

    def tearDown(self):
        self.tmp.cleanup()

    def test_smoke_runs_skipped_by_default(self):
        rows = make_report.load_results(self.dir)
        self.assertEqual([r["condition"] for r in rows], ["A", "B"])
        self.assertEqual(len(make_report.load_results(self.dir, include_smoke=True)), 3)

    def test_markdown_uses_real_numbers(self):
        rows = make_report.load_results(self.dir)
        md = make_report.to_markdown(rows)
        self.assertIn("| Tiny | A. Base, closed-book | - | 2 | 3 | 0.333 | 0.333 [", md)
        self.assertIn("10 ep, lr 0.001, clip 1", md)
        self.assertIn("| 1.000 [1.000, 1.000] |", md)  # B contains every answer

    def test_pairs_table(self):
        pm = make_report.pairs_markdown(make_report.load_results(self.dir))
        self.assertIn("| Tiny | B - A | 3 | +0.333 [", pm)
        self.assertNotIn("C - A", pm)

    def test_training_label_no_clip(self):
        self.assertEqual(make_report.training_label({"epochs": 5, "lr": 0.001, "max_grad_norm": 0}, "C"),
                         "5 ep, lr 0.001, no clip")
        self.assertEqual(make_report.training_label({}, "D"), "-")


if __name__ == "__main__":
    unittest.main()
