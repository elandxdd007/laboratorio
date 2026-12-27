"""Build results/summary.md (table) and results/summary.png (bar chart) from results/*.json.

Only full runs are included by default; pass --include-smoke to also show smoke tests.
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAMES = {
    "A": "A. Base, closed-book",
    "B": "B. Fine-tuned on passage",
    "C": "C. Fine-tuned on self-edit",
    "D": "D. Passage in context",
}


def load_results(include_smoke=False):
    rows = []
    for f in sorted((ROOT / "results").glob("*.json")):
        if "_smoke" in f.stem and not include_smoke:
            continue
        r = json.loads(f.read_text(encoding="utf-8"))
        rows.append({
            "file": f.name,
            "model": r["config"]["model"].split("/")[-1],
            "condition": r["condition"],
            "label": NAMES.get(r["condition"], r["condition"]) + (" (smoke)" if "_smoke" in f.stem else ""),
            "passages": len(r["passages"]),
            "device": r["config"]["device"],
            "minutes": round(r["total_seconds"] / 60, 1),
            **r["summary"],
        })
    rows.sort(key=lambda x: (x["model"], x["condition"], x["file"]))
    return rows


def to_markdown(rows):
    out = ["| Model | Condition | Passages | Questions | EM | Contains | F1 | Device | Minutes |",
           "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['model']} | {r['label']} | {r['passages']} | {r['n']} | {r['em']:.3f} | "
                   f"{r['contains']:.3f} | {r['f1']:.3f} | {r['device']} | {r['minutes']} |")
    return "\n".join(out) + "\n"


def plot(rows, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    labels = [f"{r['label']}\n{r['model']}" for r in rows]
    x = range(len(rows))
    w = 0.38
    fig, ax = plt.subplots(figsize=(max(6, 1.9 * len(rows)), 4.2), dpi=150)
    ax.bar([i - w / 2 for i in x], [r["contains"] for r in rows], w, label="Contains answer", color="#3b6ea8")
    ax.bar([i + w / 2 for i in x], [r["f1"] for r in rows], w, label="Token F1", color="#9bb8d9")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylim(0, 1)
    ax.set_ylabel("Score (0-1)")
    ax.set_title("Mini-SEAL: closed-book QA on SQuAD passages")
    ax.legend(frameon=False, fontsize=8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--include-smoke", action="store_true")
    args = ap.parse_args()
    rows = load_results(args.include_smoke)
    if not rows:
        raise SystemExit("no results/*.json found")
    md = to_markdown(rows)
    (ROOT / "results" / "summary.md").write_text(md, encoding="utf-8")
    plot(rows, ROOT / "results" / "summary.png")
    print(md)


if __name__ == "__main__":
    main()
