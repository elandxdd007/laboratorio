"""Passage selection from SQuAD v1.1 (validation split).

SQuAD has one row per question; several questions share the same context paragraph.
We group rows by context, keep paragraphs with enough questions and pick a fixed,
seeded random subset so every run uses exactly the same passages.
"""
import random

# Exact Hugging Face Hub commit of rajpurkar/squad used for the published results.
SQUAD_REVISION = "7b6d24c440a36b6815f21b70d25016731768db1f"


def group_by_context(records):
    """records: iterable of dicts with id, title, context, question, answers{'text': [...]}.

    Returns a list of passages in first-seen order:
    {"title", "context", "questions": [{"id", "question", "answers": [...]}]}
    """
    passages = {}
    order = []
    for r in records:
        key = r["context"]
        if key not in passages:
            passages[key] = {"title": r["title"], "context": r["context"], "questions": []}
            order.append(key)
        answers = list(dict.fromkeys(r["answers"]["text"]))  # dedupe, keep order
        passages[key]["questions"].append({"id": r["id"], "question": r["question"], "answers": answers})
    return [passages[k] for k in order]


def select_passages(passages, n, min_questions=4, max_questions=5, seed=42):
    """Deterministic seeded choice of n passages with >= min_questions questions each.

    Each chosen passage keeps its first max_questions questions.
    The passage id is the id of its first question (stable across runs).
    """
    eligible = [p for p in passages if len(p["questions"]) >= min_questions]
    if len(eligible) < n:
        raise ValueError(f"only {len(eligible)} passages have >= {min_questions} questions, asked for {n}")
    rng = random.Random(seed)
    chosen = rng.sample(eligible, n)
    out = []
    for p in chosen:
        qs = p["questions"][:max_questions]
        out.append({
            "passage_id": qs[0]["id"],
            "title": p["title"],
            "context": p["context"],
            "questions": qs,
        })
    return out


def load_squad_passages(n=40, min_questions=4, max_questions=5, seed=42):
    """Download (or read from cache) SQuAD v1.1 validation and return the fixed selection."""
    from datasets import load_dataset  # imported here so the tests do not need the package

    ds = load_dataset("rajpurkar/squad", split="validation", revision=SQUAD_REVISION)  # nosec B615: pinned
    return select_passages(group_by_context(ds), n, min_questions, max_questions, seed)


def select_disjoint_passages(passages, n, exclude_ids, min_questions=4, max_questions=5, seed=1234):
    """Like select_passages, but never returns a passage whose id (first question id) is in exclude_ids.

    Used to pick the training pool for condition E so it never overlaps the evaluation passages.
    """
    exclude_ids = set(exclude_ids)
    pool = [p for p in passages if p["questions"] and p["questions"][0]["id"] not in exclude_ids]
    return select_passages(pool, n, min_questions, max_questions, seed)


def load_squad_train_pool(n, exclude_ids, min_questions=4, max_questions=5, seed=1234):
    """Training passages for the ReST-EM round (condition E), disjoint from the evaluation passages."""
    from datasets import load_dataset

    ds = load_dataset("rajpurkar/squad", split="validation", revision=SQUAD_REVISION)  # nosec B615: pinned
    return select_disjoint_passages(group_by_context(ds), n, exclude_ids, min_questions, max_questions, seed)