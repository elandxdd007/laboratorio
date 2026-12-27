"""Build results/summary.md (tables) and results/summary.png (bar chart) from results/*.json.

Only full runs are included by default; pass --include-smoke to also show smoke tests.

Besides the mean of each metric, the report gives a 95% bootstrap interval obtained by resampling *passages*
(questions about the same passage are not independent), and paired differences between conditions of the same
model computed on the same questions.
"""
import argparse
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAMES = {
    "A": "A. Base, closed-book",
    "B": "B. Fine-tuned on passage",
    "C": "C. Fine-tuned on self-edit",
    "D": "D. Passage in context",
    "E": "E. Self-edit after 1 ReST-EM round",
}
METRICS = ("em", "contains", "f1")
PAIRS = [("B", "A"), ("C", "A"), ("C", "B"), ("E", "A"), ("E", "C"), ("E", "B"), ("D", "A")]


def passage_scores(result):
    """List of per-passage lists of question score dicts, from a run's JSON."""
    return [[{m: q[m] for m in METRICS} for q in p["questions"]] for p in result["passages"]]


def bootstrap_ci(groups, metric, reps=2000, seed=0, level=0.95):
    """Percentile bootstrap interval of the question-level mean, resampling whole groups (passages)."""
    groups = [g for g in groups if g]
    if not groups:
        return (0.0, 0.0)
    rng = random.Random(seed)
    means = []
    for _ in range(reps):
        tot = cnt = 0.0
        for _ in range(len(groups)):
            g = groups[rng.randrange(len(groups))]
            tot += sum(s[metric] for s in g)
            cnt += len(g)
        means.append(tot / cnt)
    means.sort()
    lo = means[int((1 - level) / 2 * reps)]
    hi = means[min(reps - 1, int((1 + level) / 2 * reps))]
    return (lo, hi)


def paired_groups(res_x, res_y):
    """Per-passage lists of (score_x, score_y) for the questions both runs answered (matched by question id)."""
    y_by_id = {q["id"]: q for p in res_y["passages"] for q in p["questions"]}
    groups = []
    for p in res_x["passages"]:
        g = [({m: q[m] for m in METRICS}, {m: y_by_id[q["id"]][m] for m in METRICS})
             for q in p["questions"] if q["id"] in y_by_id]
        if g:
            groups.append(g)
    return groups


def paired_diff(res_x, res_y, metric, reps=2000, seed=0):
    """Mean of (x - y) over shared questions, with a passage-level bootstrap 95% interval."""
    groups = [[{metric: sx[metric] - sy[metric]} for sx, sy in g] for g in paired_groups(res_x, res_y)]
    n = sum(len(g) for g in groups)
    if n == 0:
        return {"n": 0, "diff": 0.0, "lo": 0.0, "hi": 0.0}
    diff = sum(s[metric] for g in groups for s in g) / n
    lo, hi = bootstrap_ci(groups, metric, reps=reps, seed=seed)
    return {"n": n, "diff": diff, "lo": lo, "hi": hi}


def training_label(config, condition):
    if condition not in ("B", "C", "E"):
        return "-"
    clip = config.get("max_grad_norm")
    clip_txt = f"clip {clip:g}" if clip else "no clip"
    return f"{config.get('epochs')} ep, lr {config.get('lr'):g}, {clip_txt}"


def load_results(results_dir=None, include_smoke=False):
    results_dir = Path(results_dir) if results_dir else ROOT / "results"
    rows = []
    for f in sorted(results_dir.glob("*.json")):
        smoke = "_smoke" in f.stem
        if smoke and not include_smoke:
            continue
        r = json.loads(f.read_text(encoding="utf-8"))
        if not isinstance(r, dict) or "summary" not in r or "passages" not in r:
            continue  # not a run file (e.g. the ReST-EM log or the E self-edits)
        groups = passage_scores(r)
        ci = {m: bootstrap_ci(groups, m) for m in METRICS}
        rows.append({
            "file": f.name,
            "model": r["config"]["model"].split("/")[-1],
            "condition": r["condition"],
            "label": NAMES.get(r["condition"], r["condition"]) + (" (smoke)" if smoke else ""),
            "training": training_label(r["config"], r["condition"]),
            "passages": len(r["passages"]),
            "device": r["config"]["device"],
            "minutes": round(r["total_seconds"] / 60, 1),
            "ci": ci,
            "raw": r,
            **r["summary"],
        })
    order = {c: i for i, c in enumerate("ABCED")}  # D (passage in the prompt) last: it is the upper bound
    rows.sort(key=lambda x: (x["model"], order.get(x["condition"], 9), x["file"]))
    return rows


def to_markdown(rows):
    out = ["| Model | Condition | Training | Passages | Questions | EM | Contains [95% CI] | F1 [95% CI] | Device | Minutes |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        c, f = r["ci"]["contains"], r["ci"]["f1"]
        out.append(f"| {r['model']} | {r['label']} | {r['training']} | {r['passages']} | {r['n']} | {r['em']:.3f} | "
                   f"{r['contains']:.3f} [{c[0]:.3f}, {c[1]:.3f}] | {r['f1']:.3f} [{f[0]:.3f}, {f[1]:.3f}] | "
                   f"{r['device']} | {r['minutes']} |")
    return "\n".join(out) + "\n"


def pairs_markdown(rows):
    """Paired differences between full runs of the same model (same questions)."""
    full = {(r["model"], r["condition"]): r for r in rows if "(smoke)" not in r["label"]}
    lines = []
    for model in sorted({m for m, _ in full}):
        for x, y in PAIRS:
            if (model, x) in full and (model, y) in full:
                rx, ry = full[(model, x)]["raw"], full[(model, y)]["raw"]
                d = {m: paired_diff(rx, ry, m) for m in METRICS}
                lines.append(f"| {model} | {x} - {y} | {d['f1']['n']} | "
                             + " | ".join(f"{d[m]['diff']:+.3f} [{d[m]['lo']:+.3f}, {d[m]['hi']:+.3f}]" for m in METRICS)
                             + " |")
    if not lines:
        return ""
    head = ["| Model | Difference | Questions | EM [95% CI] | Contains [95% CI] | F1 [95% CI] |",
            "|---|---|---|---|---|---|"]
    return "\n".join(head + lines) + "\n"


def plot(rows, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    labels = [f"{r['label']}\n{r['model']}" for r in rows]
    x = list(range(len(rows)))
    w = 0.26
    series = [("em", "Exact match", "#1f4e79"), ("contains", "Contains answer", "#3b6ea8"),
              ("f1", "Token F1", "#9bb8d9")]
    fig, ax = plt.subplots(figsize=(max(6.5, 2.0 * len(rows)), 4.4), dpi=150)
    for k, (m, name, color) in enumerate(series):
        xs = [i + (k - 1) * w for i in x]
        vals = [r[m] for r in rows]
        err = [[r[m] - r["ci"][m][0] for r in rows], [r["ci"][m][1] - r[m] for r in rows]]
        ax.bar(xs, vals, w, label=name, color=color, yerr=err, capsize=2, error_kw={"elinewidth": 0.8})
        for xi, v, r in zip(xs, vals, rows):
            ax.text(xi, r["ci"][m][1] + 0.01, f"{v:.2f}", ha="center", va="bottom", fontsize=6)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylim(0, 1)
    ax.set_ylabel("Score (0-1), 95% bootstrap CI")
    ax.set_title("Mini-SEAL: closed-book QA on SQuAD passages\n(A, B, C, E: no passage at test time; D: passage in the prompt)", fontsize=10)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--include-smoke", action="store_true")
    ap.add_argument("--results-dir", default=None, help="default: results/ next to this script")
    args = ap.parse_args()
    results_dir = Path(args.results_dir) if args.results_dir else ROOT / "results"
    rows = load_results(results_dir, args.include_smoke)
    if not rows:
        raise SystemExit("no results/*.json found")
    md = "## Results\n\n" + to_markdown(rows)
    pm = pairs_markdown(rows)
    if pm:
        md += "\n## Paired differences (same questions)\n\n" + pm
    md += ("\nIntervals: 95% percentile bootstrap, 2000 resamples of passages, seed 0. "
           "Generated by make_report.py from results/*.json.\n")
    (results_dir / "summary.md").write_text(md, encoding="utf-8")
    plot(rows, results_dir / "summary.png")
    print(md)


if __name__ == "__main__":
    main()
