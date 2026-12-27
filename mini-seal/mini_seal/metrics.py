"""SQuAD-style answer scoring: normalized exact match, contains-answer and token F1.

Normalization follows the official SQuAD v1.1 evaluation script
(lowercase, strip punctuation, drop English articles, collapse whitespace).
"""
import re
import string
from collections import Counter

_ARTICLES = re.compile(r"\b(a|an|the)\b")
_PUNCT = set(string.punctuation)


def normalize_answer(text):
    """Lowercase, remove punctuation and articles, collapse whitespace."""
    text = text.lower()
    text = "".join(ch for ch in text if ch not in _PUNCT)
    text = _ARTICLES.sub(" ", text)
    return " ".join(text.split())


def exact_match(prediction, gold_answers):
    pred = normalize_answer(prediction)
    return float(any(pred == normalize_answer(g) for g in gold_answers))


def contains_answer(prediction, gold_answers):
    """1.0 if any normalized gold answer appears as a whole-word span in the normalized prediction."""
    pred = " " + normalize_answer(prediction) + " "
    for g in gold_answers:
        gn = normalize_answer(g)
        if gn and (" " + gn + " ") in pred:
            return 1.0
    return 0.0


def _f1(pred_tokens, gold_tokens):
    if not pred_tokens or not gold_tokens:
        return float(pred_tokens == gold_tokens)
    common = Counter(pred_tokens) & Counter(gold_tokens)
    same = sum(common.values())
    if same == 0:
        return 0.0
    precision = same / len(pred_tokens)
    recall = same / len(gold_tokens)
    return 2 * precision * recall / (precision + recall)


def token_f1(prediction, gold_answers):
    pred_tokens = normalize_answer(prediction).split()
    return max(_f1(pred_tokens, normalize_answer(g).split()) for g in gold_answers)


def score(prediction, gold_answers):
    return {
        "em": exact_match(prediction, gold_answers),
        "contains": contains_answer(prediction, gold_answers),
        "f1": token_f1(prediction, gold_answers),
    }


def aggregate(scores):
    """Mean of each metric over a list of score dicts."""
    if not scores:
        return {"n": 0, "em": 0.0, "contains": 0.0, "f1": 0.0}
    n = len(scores)
    return {
        "n": n,
        "em": sum(s["em"] for s in scores) / n,
        "contains": sum(s["contains"] for s in scores) / n,
        "f1": sum(s["f1"] for s in scores) / n,
    }
