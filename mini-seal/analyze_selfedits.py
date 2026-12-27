"""Describe the self-edits of conditions C and E (and of the ReST-EM round): how many lines, and how much of
them is copied word for word from the passage. Writes results/selfedit_analysis.md and .json.

"Copied line": after SQuAD normalization (lowercase, no punctuation or articles), the whole line appears inside
the normalized passage. "Copied tokens": share of the self-edit's 8-word windows that also appear in the passage.
"""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("HF_HOME", str(ROOT / "_cache"))

from mini_seal.metrics import normalize_answer  # noqa: E402
from mini_seal.selfedit import parse_self_edit  # noqa: E402


def ngrams(tokens, n=8):
    return [tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)]


def copy_stats(raw, passage):
    """Lines, share of lines copied verbatim, and share of 8-gram windows found in the passage."""
    lines = parse_self_edit(raw)
    p_norm = " " + normalize_answer(passage) + " "
    copied = sum(1 for line in lines if (" " + normalize_answer(line) + " ") in p_norm)
    p_grams = set(ngrams(normalize_answer(passage).split()))
    s_grams = ngrams(normalize_answer(" ".join(lines)).split())
    overlap = (sum(1 for g in s_grams if g in p_grams) / len(s_grams)) if s_grams else 0.0
    return {"lines": len(lines), "copied_lines": copied,
            "copied_line_share": (copied / len(lines)) if lines else 0.0, "ngram_overlap": overlap}


def summarize(stats):
    n = len(stats)
    if n == 0:
        return {"n": 0}
    return {
        "n": n,
        "mean_lines": sum(s["lines"] for s in stats) / n,
        "mean_copied_line_share": sum(s["copied_line_share"] for s in stats) / n,
        "mean_ngram_overlap": sum(s["ngram_overlap"] for s in stats) / n,
    }


def main():
    from datasets import load_dataset

    from mini_seal.data import SQUAD_REVISION, group_by_context

    squad = load_dataset("rajpurkar/squad", split="validation", revision=SQUAD_REVISION)  # nosec B615: pinned
    by_id = {p["questions"][0]["id"]: p["context"] for p in group_by_context(squad)}
    out = {}
    for f in sorted((ROOT / "results").glob("*_C.json")) + sorted((ROOT / "results").glob("*_E.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        stats = [copy_stats(p["self_edit_raw"], by_id[p["passage_id"]]) for p in r["passages"]]
        out[f.stem] = summarize(stats)
    for f in sorted((ROOT / "results").glob("*_E_restem.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        kept, dropped = [], []
        for p in r["train_passages"]:
            for s in p["samples"]:
                (kept if s["kept"] else dropped).append(copy_stats(s["self_edit_raw"], by_id[p["passage_id"]]))
        out[f.stem + " (kept)"] = summarize(kept)
        out[f.stem + " (not kept)"] = summarize(dropped)

    md = ["| Self-edits | Count | Lines (mean) | Lines copied verbatim (mean share) | 8-gram overlap with passage (mean) |",
          "|---|---|---|---|---|"]
    for k, s in out.items():
        if s["n"]:
            md.append(f"| {k} | {s['n']} | {s['mean_lines']:.2f} | {s['mean_copied_line_share']:.3f} | "
                      f"{s['mean_ngram_overlap']:.3f} |")
    text = "\n".join(md) + "\n"
    (ROOT / "results" / "selfedit_analysis.md").write_text(text, encoding="utf-8")
    (ROOT / "results" / "selfedit_analysis.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
