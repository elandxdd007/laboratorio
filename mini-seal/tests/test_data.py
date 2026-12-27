import unittest

from mini_seal.data import group_by_context, select_disjoint_passages, select_passages
from mini_seal.selfedit import parse_self_edit


def _fake_records(n_contexts=10, q_per_context=5):
    rows = []
    for c in range(n_contexts):
        for q in range(q_per_context - (c % 3)):  # some contexts get fewer questions
            rows.append({
                "id": f"c{c}q{q}",
                "title": f"Title {c}",
                "context": f"Context number {c}.",
                "question": f"Question {q} about {c}?",
                "answers": {"text": [f"ans{c}{q}", f"ans{c}{q}"], "answer_start": [0, 0]},
            })
    return rows


class TestData(unittest.TestCase):
    def test_grouping(self):
        groups = group_by_context(_fake_records())
        self.assertEqual(len(groups), 10)
        self.assertEqual(len(groups[0]["questions"]), 5)
        self.assertEqual(groups[0]["questions"][0]["answers"], ["ans00"])  # duplicates removed

    def test_selection_is_deterministic(self):
        groups = group_by_context(_fake_records())
        a = select_passages(groups, 3, min_questions=4, max_questions=3, seed=7)
        b = select_passages(groups, 3, min_questions=4, max_questions=3, seed=7)
        self.assertEqual([p["passage_id"] for p in a], [p["passage_id"] for p in b])
        for p in a:
            self.assertEqual(len(p["questions"]), 3)

    def test_min_questions_filter(self):
        groups = group_by_context(_fake_records())
        chosen = select_passages(groups, 6, min_questions=4, max_questions=5, seed=1)
        for p in chosen:
            self.assertGreaterEqual(len(p["questions"]), 4)
        with self.assertRaises(ValueError):
            select_passages(groups, 9, min_questions=5)

    def test_disjoint_selection_never_overlaps(self):
        groups = group_by_context(_fake_records(n_contexts=30))
        evaluation = select_passages(groups, 8, min_questions=4, seed=42)
        eval_ids = [p["passage_id"] for p in evaluation]
        train = select_disjoint_passages(groups, 8, eval_ids, min_questions=4, seed=1234)
        self.assertEqual(len(train), 8)
        self.assertFalse(set(eval_ids) & {p["passage_id"] for p in train})
        self.assertFalse({p["context"] for p in evaluation} & {p["context"] for p in train})

class TestSelfEditParsing(unittest.TestCase):
    def test_parse(self):
        raw = ("Here are the implications:\n"
               "1. The Broncos won Super Bowl 50 in 2016.\n"
               "- The game was played at Levi's Stadium.\n"
               "* Short one\n"
               "2) The Broncos won Super Bowl 50 in 2016.\n"
               "\n"
               "**Peyton Manning was the Broncos quarterback.**")
        lines = parse_self_edit(raw)
        self.assertEqual(lines, [
            "The Broncos won Super Bowl 50 in 2016.",
            "The game was played at Levi's Stadium.",
            "Peyton Manning was the Broncos quarterback.",
        ])

    def test_max_lines(self):
        raw = "\n".join(f"Sentence number {i} is long enough." for i in range(50))
        self.assertEqual(len(parse_self_edit(raw, max_lines=20)), 20)


if __name__ == "__main__":
    unittest.main()
