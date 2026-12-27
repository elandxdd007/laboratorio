"""GLaDOS (tester) independent check of every number in README.md and results/summary.md.

Recomputes, from the per-question records in results/*.json only:
  - EM / contains / F1 per question with an independent re-implementation of the SQuAD v1.1 scorer,
    and compares them with the stored per-question scores and the stored summary;
  - passages / questions per run, question ids shared across conditions;
  - 95% passage-level bootstrap intervals (same algorithm as described in the README, re-written here) and
    paired differences; plus a second bootstrap with another seed to show the intervals are not seed artefacts;
  - the side claims of the README (long answers, empty answers, ReST-EM counts, self-edit copy statistics,
    smoke-test table, CPU vs GPU A/D predictions);
  - optionally (--rerun results/glados) compares the GLaDOS re-runs with the stored runs.

Usage:  .venv\\Scripts\\python.exe glados_check.py [--rerun results/glados] [--out results/glados/check.json]
Writes nothing unless --out is given. Exit code 1 if any README/summary number does not match.
"""
import argparse
import json
import random
import re
import string
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RES = ROOT / "results"
M = ("em", "contains", "f1")

# ----------------------------------------------------------------------------- independent SQuAD scorer
_P = set(string.punctuation)


def norm(s):
    s = s.lower()
    s = "".join(c for c in s if c not in _P)
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    return " ".join(s.split())


def f1_one(pred, gold):
    p, g = norm(pred).split(), norm(gold).split()
    if not p or not g:
        return float(p == g)
    same = sum((Counter(p) & Counter(g)).values())
    if same == 0:
        return 0.0
    pr, rc = same / len(p), same / len(g)
    return 2 * pr * rc / (pr + rc)


def scores(pred, golds):
    np_ = norm(pred)
    em = float(any(np_ == norm(g) for g in golds))
    padded = f" {np_} "
    cont = float(any(norm(g) and f" {norm(g)} " in padded for g in golds))
    f1 = max(f1_one(pred, g) for g in golds)
    return {"em": em, "contains": cont, "f1": f1}


# ----------------------------------------------------------------------------- bootstrap
def boot(groups, metric, reps=2000, seed=0):
    groups = [g for g in groups if g]
    rng = random.Random(seed)
    means = []
    for _ in range(reps):
        t = c = 0.0
        for _ in range(len(groups)):
            g = groups[rng.randrange(len(groups))]
            t += sum(x[metric] for x in g)
            c += len(g)
        means.append(t / c)
    means.sort()
    return means[int(0.025 * reps)], means[min(reps - 1, int(0.975 * reps))]


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def groups_of(run):
    return [[{m: q[m] for m in M} for q in p["questions"]] for p in run["passages"]]


def paired(rx, ry, metric, seed=0):
    yb = {q["id"]: q for p in ry["passages"] for q in p["questions"]}
    gs = [[{metric: q[metric] - yb[q["id"]][metric]} for q in p["questions"] if q["id"] in yb] for p in rx["passages"]]
    gs = [g for g in gs if g]
    n = sum(len(g) for g in gs)
    d = sum(x[metric] for g in gs for x in g) / n
    lo, hi = boot(gs, metric, seed=seed)
    return n, d, lo, hi


FAIL = []
LOG = []


def check(label, got, want, tol=0.0005):
    ok = abs(got - want) <= tol if isinstance(want, float) else got == want
    LOG.append({"check": label, "readme": want, "recomputed": got, "ok": ok})
    if not ok:
        FAIL.append(label)
    print(f"{'OK ' if ok else 'BAD'} {label}: readme={want} recomputed={got if not isinstance(got, float) else round(got, 4)}")
    return ok


# ----------------------------------------------------------------------------- numbers stated in README.md
README_MAIN = {  # (model, cond): (em, contains, c_lo, c_hi, f1, f_lo, f_hi)
    ("Qwen2.5-0.5B-Instruct", "A"): (0.026, 0.053, 0.026, 0.089, 0.119, 0.082, 0.160),
    ("Qwen2.5-0.5B-Instruct", "B"): (0.116, 0.317, 0.254, 0.380, 0.274, 0.218, 0.329),
    ("Qwen2.5-0.5B-Instruct", "C"): (0.058, 0.122, 0.063, 0.188, 0.107, 0.062, 0.157),
    ("Qwen2.5-0.5B-Instruct", "E"): (0.069, 0.212, 0.154, 0.275, 0.179, 0.135, 0.223),
    ("Qwen2.5-0.5B-Instruct", "D"): (0.534, 0.651, 0.570, 0.726, 0.652, 0.589, 0.711),
    ("Qwen2.5-1.5B-Instruct", "A"): (0.090, 0.127, 0.081, 0.176, 0.185, 0.136, 0.237),
    ("Qwen2.5-1.5B-Instruct", "B"): (0.249, 0.349, 0.280, 0.422, 0.391, 0.331, 0.456),
    ("Qwen2.5-1.5B-Instruct", "C"): (0.132, 0.217, 0.153, 0.283, 0.242, 0.177, 0.310),
    ("Qwen2.5-1.5B-Instruct", "D"): (0.651, 0.852, 0.784, 0.911, 0.835, 0.780, 0.884),
}
README_PAIRS_F1 = {  # (model, x, y): (diff, lo, hi)
    ("Qwen2.5-0.5B-Instruct", "B", "A"): (0.155, 0.104, 0.202),
    ("Qwen2.5-0.5B-Instruct", "C", "A"): (-0.013, -0.071, 0.050),
    ("Qwen2.5-0.5B-Instruct", "C", "B"): (-0.167, -0.242, -0.098),
    ("Qwen2.5-0.5B-Instruct", "E", "C"): (0.072, 0.021, 0.121),
    ("Qwen2.5-0.5B-Instruct", "E", "A"): (0.059, 0.007, 0.113),
    ("Qwen2.5-1.5B-Instruct", "B", "A"): (0.206, 0.148, 0.262),
    ("Qwen2.5-1.5B-Instruct", "C", "A"): (0.057, -0.004, 0.112),
    ("Qwen2.5-1.5B-Instruct", "C", "B"): (-0.149, -0.234, -0.066),
}
# all pairs of results/summary.md: (model, x, y): {metric: (diff, lo, hi)}
SUMMARY_PAIRS = {
    ("Qwen2.5-0.5B-Instruct", "B", "A"): {"em": (0.090, 0.044, 0.135), "contains": (0.265, 0.206, 0.319), "f1": (0.155, 0.104, 0.202)},
    ("Qwen2.5-0.5B-Instruct", "C", "A"): {"em": (0.032, -0.011, 0.075), "contains": (0.069, 0.005, 0.135), "f1": (-0.013, -0.071, 0.050)},
    ("Qwen2.5-0.5B-Instruct", "C", "B"): {"em": (-0.058, -0.114, -0.005), "contains": (-0.196, -0.275, -0.115), "f1": (-0.167, -0.242, -0.098)},
    ("Qwen2.5-0.5B-Instruct", "E", "A"): {"em": (0.042, 0.005, 0.079), "contains": (0.159, 0.090, 0.230), "f1": (0.059, 0.007, 0.113)},
    ("Qwen2.5-0.5B-Instruct", "E", "C"): {"em": (0.011, -0.036, 0.053), "contains": (0.090, 0.011, 0.174), "f1": (0.072, 0.021, 0.121)},
    ("Qwen2.5-0.5B-Instruct", "E", "B"): {"em": (-0.048, -0.103, 0.005), "contains": (-0.106, -0.181, -0.026), "f1": (-0.095, -0.165, -0.032)},
    ("Qwen2.5-0.5B-Instruct", "D", "A"): {"em": (0.508, 0.432, 0.585), "contains": (0.598, 0.518, 0.674), "f1": (0.533, 0.466, 0.598)},
    ("Qwen2.5-1.5B-Instruct", "B", "A"): {"em": (0.159, 0.103, 0.219), "contains": (0.222, 0.160, 0.287), "f1": (0.206, 0.148, 0.262)},
    ("Qwen2.5-1.5B-Instruct", "C", "A"): {"em": (0.042, -0.010, 0.095), "contains": (0.090, 0.026, 0.158), "f1": (0.057, -0.004, 0.112)},
    ("Qwen2.5-1.5B-Instruct", "C", "B"): {"em": (-0.116, -0.198, -0.038), "contains": (-0.132, -0.220, -0.043), "f1": (-0.149, -0.234, -0.066)},
    ("Qwen2.5-1.5B-Instruct", "D", "A"): {"em": (0.561, 0.489, 0.630), "contains": (0.725, 0.658, 0.793), "f1": (0.650, 0.593, 0.703)},
}
SMOKE = {  # tag: {cond: (em, contains, f1)}
    "ep5clip1": {"B": (0.040, 0.120, 0.168), "C": (0.000, 0.040, 0.037)},
    "ep5noclip": {"B": (0.080, 0.200, 0.231), "C": (0.080, 0.200, 0.175)},
    "ep10clip1": {"B": (0.160, 0.240, 0.231), "C": (0.000, 0.160, 0.053)},
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rerun", default=None, help="folder with GLaDOS re-runs (results/glados)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    runs = {}
    for f in sorted(RES.glob("Qwen2.5-*_?.json")):
        r = load(f)
        runs[(r["config"]["model"].split("/")[-1], r["condition"])] = r

    print("== 1. per-question rescoring, counts, config")
    ids_ref = None
    for (model, cond), r in runs.items():
        qs = [q for p in r["passages"] for q in p["questions"]]
        bad = sum(1 for q in qs if any(abs(scores(q["prediction"], q["answers"])[m] - q[m]) > 1e-9 for m in M))
        check(f"{model} {cond}: stored per-question scores == independent rescoring (mismatches)", bad, 0)
        check(f"{model} {cond}: passages", len(r["passages"]), 40)
        check(f"{model} {cond}: questions", len(qs), 189)
        check(f"{model} {cond}: summary.n", r["summary"]["n"], 189)
        check(f"{model} {cond}: unique question ids", len({q['id'] for q in qs}), 189)
        ids = [q["id"] for q in qs]
        ids_ref = ids_ref or ids
        check(f"{model} {cond}: same question ids/order as 0.5B A", ids == ids_ref, True)
        for m in M:
            mean = sum(q[m] for q in qs) / len(qs)
            check(f"{model} {cond}: stored summary.{m} == mean of questions", r["summary"][m], round(mean, 12), tol=1e-9)
        c = r["config"]
        exp_dtype = "bfloat16" if "1.5B" in model else "float32"
        check(f"{model} {cond}: config dtype", c.get("dtype", "float32"), exp_dtype)
        check(f"{model} {cond}: config device", c["device"], "cuda")
        check(f"{model} {cond}: config seed/limit", (c["seed"], c["limit"], c["n_passages"], c["max_questions"]), (42, 0, 40, 5))
        if cond in "BCE":
            check(f"{model} {cond}: config 5 ep / lr 1e-3 / no clip / r16 a32",
                  (c["epochs"], c["lr"], c["max_grad_norm"], c["rank"], c["alpha"]), (5, 0.001, 0.0, 16, 32))
            restored = [p.get("base_restored") for p in r["passages"] if p.get("train_steps", 0) > 0]
            check(f"{model} {cond}: base_restored True for every trained passage", all(restored), True)
            check(f"{model} {cond}: passages actually trained", len(restored), 40)

    print("== 2. README main tables + bootstrap CIs (seed 0, 2000 reps)")
    robust = {}
    for key, want in README_MAIN.items():
        r = runs[key]
        g = groups_of(r)
        s = r["summary"]
        clo, chi = boot(g, "contains")
        flo, fhi = boot(g, "f1")
        got = (s["em"], s["contains"], clo, chi, s["f1"], flo, fhi)
        names = ("EM", "contains", "contains lo", "contains hi", "F1", "F1 lo", "F1 hi")
        for n, a, b in zip(names, got, want):
            check(f"README {key[0]} {key[1]} {n}", round(a, 3), b, tol=1e-9)
        # robustness: another bootstrap seed
        robust[f"{key[0]} {key[1]} F1 CI seed=1"] = [round(x, 3) for x in boot(g, "f1", seed=1)]

    print("== 3. paired differences (README + summary.md)")
    for (model, x, y), want in SUMMARY_PAIRS.items():
        for m in M:
            n, d, lo, hi = paired(runs[(model, x)], runs[(model, y)], m)
            check(f"summary {model} {x}-{y} {m} n", n, 189)
            for nm, a, b in zip(("diff", "lo", "hi"), (d, lo, hi), want[m]):
                check(f"summary {model} {x}-{y} {m} {nm}", round(a, 3), b, tol=1e-9)
    for (model, x, y), want in README_PAIRS_F1.items():
        n, d, lo, hi = paired(runs[(model, x)], runs[(model, y)], "f1")
        for nm, a, b in zip(("diff", "lo", "hi"), (d, lo, hi), want):
            check(f"README {model} {x}-{y} F1 {nm}", round(a, 3), b, tol=1e-9)
        robust[f"{model} {x}-{y} F1 CI seed=1"] = [round(v, 3) for v in paired(runs[(model, x)], runs[(model, y)], "f1", seed=1)[2:]]

    print("== 4. side claims in README 'What we see'")
    def preds(model, cond):
        return [q["prediction"] for p in runs[(model, cond)]["passages"] for q in p["questions"]]
    s05, s15 = "Qwen2.5-0.5B-Instruct", "Qwen2.5-1.5B-Instruct"
    check("B 0.5B answers > 15 words", sum(len(x.split()) > 15 for x in preds(s05, "B")), 39)
    check("A 0.5B answers > 15 words", sum(len(x.split()) > 15 for x in preds(s05, "A")), 2)
    check("C 0.5B empty answers", sum(not x.strip() for x in preds(s05, "C")), 67)
    check("C 1.5B empty answers", sum(not x.strip() for x in preds(s15, "C")), 15)
    check("B 1.5B answers > 15 words", sum(len(x.split()) > 15 for x in preds(s15, "B")), 3)
    # B - A F1 at 0.5B (0.119 -> 0.274) already checked. C - A interval includes 0:
    n, d, lo, hi = paired(runs[(s05, "C")], runs[(s05, "A")], "f1")
    check("0.5B C-A F1 interval includes 0", lo <= 0 <= hi, True)
    n, d, lo, hi = paired(runs[(s15, "C")], runs[(s15, "A")], "f1")
    check("1.5B C-A F1 interval includes 0", lo <= 0 <= hi, True)
    check("1.5B C above A on every metric", all(runs[(s15, "C")]["summary"][m] > runs[(s15, "A")]["summary"][m] for m in M), True)
    n, d, lo, hi = paired(runs[(s05, "E")], runs[(s05, "C")], "contains")
    check("0.5B E-C contains diff", round(d, 3), 0.090, tol=1e-9)

    print("== 5. ReST-EM log and E self-edits")
    rl = load(RES / f"{s05}_E_restem.json")
    samples = [s for p in rl["train_passages"] for s in p["samples"]]
    check("ReST-EM training passages", len(rl["train_passages"]), 24)
    check("ReST-EM samples", len(samples), 72)
    check("ReST-EM kept (reward > 0)", sum(s["reward"] > 0 for s in samples), 29)
    check("ReST-EM kept flag == reward > 0", all(s["kept"] == (s["reward"] > 0) for s in samples), True)
    check("ReST-EM n_kept field", rl["n_kept"], 29)
    eval_ids = {p["passage_id"] for p in runs[(s05, "A")]["passages"]}
    check("ReST-EM train passages disjoint from the 40 eval passages",
          len(eval_ids & {p["passage_id"] for p in rl["train_passages"]}), 0)
    check("ReST-EM config (lr 3e-4, 2 gen epochs, k=3)", (rl["config"]["gen_lr"], rl["config"]["gen_epochs"], rl["config"]["k"]),
          (0.0003, 2, 3))
    se = load(RES / f"{s05}_E_selfedits.json")
    check("E run used exactly the self-edits of E_selfedits.json",
          all(p["self_edit_raw"] == se[p["passage_id"]] for p in runs[(s05, "E")]["passages"]), True)
    check("E self-edits differ from C self-edits (count of identical)",
          sum(p["self_edit_raw"] == q["self_edit_raw"] for p, q in zip(runs[(s05, "E")]["passages"], runs[(s05, "C")]["passages"])), 0)

    print("== 6. self-edit analysis numbers (results/selfedit_analysis.json)")
    sa = load(RES / "selfedit_analysis.json")
    check("C 0.5B mean lines", round(sa[f"{s05}_C"]["mean_lines"], 2), 7.62, tol=1e-9)
    check("E 0.5B mean lines", round(sa[f"{s05}_E"]["mean_lines"], 2), 3.88, tol=1e-9)
    check("C 0.5B 8-gram overlap", round(sa[f"{s05}_C"]["mean_ngram_overlap"], 3), 0.265, tol=1e-9)
    check("E 0.5B 8-gram overlap", round(sa[f"{s05}_E"]["mean_ngram_overlap"], 3), 0.492, tol=1e-9)
    check("kept 8-gram overlap", round(sa[f"{s05}_E_restem (kept)"]["mean_ngram_overlap"], 3), 0.328, tol=1e-9)
    check("not kept 8-gram overlap", round(sa[f"{s05}_E_restem (not kept)"]["mean_ngram_overlap"], 3), 0.218, tol=1e-9)
    check("C 1.5B 8-gram overlap", round(sa[f"{s15}_C"]["mean_ngram_overlap"], 3), 0.066, tol=1e-9)
    # recompute the line counts directly from the run files (parse_self_edit is the project's definition)
    from mini_seal.selfedit import parse_self_edit
    for model, cond, key in ((s05, "C", f"{s05}_C"), (s05, "E", f"{s05}_E"), (s15, "C", f"{s15}_C")):
        ps = runs[(model, cond)]["passages"]
        ml = sum(len(parse_self_edit(p["self_edit_raw"])) for p in ps) / len(ps)
        check(f"{key} mean lines recomputed from run file", round(ml, 3), round(sa[key]["mean_lines"], 3), tol=1e-9)
        check(f"{key} self_edit_lines field == parse_self_edit", all(p["self_edit_lines"] == len(parse_self_edit(p["self_edit_raw"])) for p in ps), True)
    try:
        import os
        os.environ.setdefault("HF_HOME", str(ROOT / "_cache"))
        os.environ.setdefault("HF_DATASETS_OFFLINE", "1")
        from datasets import load_dataset

        from mini_seal.data import group_by_context
        by_id = {p["questions"][0]["id"]: p["context"] for p in group_by_context(load_dataset("rajpurkar/squad", split="validation"))}

        def overlap(raw, ctx, n=8):
            lines = parse_self_edit(raw)
            pt = norm(ctx).split()
            pg = {tuple(pt[i:i + n]) for i in range(len(pt) - n + 1)}
            st = norm(" ".join(lines)).split()
            sg = [tuple(st[i:i + n]) for i in range(len(st) - n + 1)]
            return sum(g in pg for g in sg) / len(sg) if sg else 0.0
        for model, cond, key in ((s05, "C", f"{s05}_C"), (s05, "E", f"{s05}_E"), (s15, "C", f"{s15}_C")):
            ps = runs[(model, cond)]["passages"]
            ov = sum(overlap(p["self_edit_raw"], by_id[p["passage_id"]]) for p in ps) / len(ps)
            check(f"{key} 8-gram overlap recomputed (own code)", round(ov, 3), round(sa[key]["mean_ngram_overlap"], 3), tol=1e-9)
        kept = [overlap(s["self_edit_raw"], by_id[p["passage_id"]]) for p in rl["train_passages"] for s in p["samples"] if s["kept"]]
        nk = [overlap(s["self_edit_raw"], by_id[p["passage_id"]]) for p in rl["train_passages"] for s in p["samples"] if not s["kept"]]
        check("kept overlap recomputed (own code)", round(sum(kept) / len(kept), 3), 0.328, tol=1e-9)
        check("not kept overlap recomputed (own code)", round(sum(nk) / len(nk), 3), 0.218, tol=1e-9)
    except Exception as e:  # dataset not cached: report, do not fail
        print("SKIP 8-gram recomputation:", repr(e))

    print("== 7. smoke table (setting choice)")
    for tag, conds in SMOKE.items():
        for cond, want in conds.items():
            r = load(RES / "smoke" / f"{s05}_{cond}_smoke5_{tag}.json")
            qs = [q for p in r["passages"] for q in p["questions"]]
            got = tuple(round(sum(q[m] for q in qs) / len(qs), 3) for m in M)
            check(f"smoke {tag} {cond} (EM, contains, F1)", got, want)
            check(f"smoke {tag} {cond} 25 questions, 5 passages", (len(qs), len(r["passages"])), (25, 5))
            # max_grad_norm absent = run made before the option existed (that code had no clipping)
            ep = 10 if "ep10" in tag else 5
            clip = 0.0 if "noclip" in tag else 1.0
            check(f"smoke {tag} {cond} config", (r["config"]["epochs"], float(r["config"].get("max_grad_norm", 0.0) or 0), r["config"]["device"]),
                  (ep, clip, "cpu"))
    a05 = [p["passage_id"] for p in runs[(s05, "A")]["passages"]][:5]
    r = load(RES / "smoke" / f"{s05}_B_smoke5_ep5noclip.json")
    check("smoke passages are the first 5 of the 40", [p["passage_id"] for p in r["passages"]], a05)
    best = max(SMOKE, key=lambda t: (SMOKE[t]["B"][2] + SMOKE[t]["C"][2]) / 2)
    check("setting with best mean F1 over B and C", best, "ep5noclip")
    # Does the full 0.5B B/C run reproduce the smoke ep5noclip numbers on its first 5 passages? (CPU vs GPU)
    for cond in "BC":
        sm = load(RES / "smoke" / f"{s05}_{cond}_smoke5_ep5noclip.json")
        full5 = runs[(s05, cond)]["passages"][:5]
        same = sum(a["prediction"] == b["prediction"] for p, q in zip(sm["passages"], full5)
                   for a, b in zip(p["questions"], q["questions"]))
        f1f = sum(q["f1"] for p in full5 for q in p["questions"]) / 25
        print(f"INFO smoke(cpu) vs full(gpu) first 5 passages, {cond}: identical predictions {same}/25, "
              f"F1 smoke {sum(q['f1'] for p in sm['passages'] for q in p['questions']) / 25:.3f} vs full {f1f:.3f}")
        LOG.append({"info": f"smoke cpu vs full gpu {cond}", "identical_predictions": same, "f1_full_first5": f1f})

    print("== 8. CPU session 1 vs GPU A/D")
    for cond in "AD":
        cpu = load(RES / "cpu_session1" / f"{s05}_{cond}.json")
        a = [q["prediction"] for p in cpu["passages"] for q in p["questions"]]
        b = preds(s05, cond)
        check(f"{cond}: CPU and GPU give the same 189 predictions", (len(a), a == b), (189, True))
        check(f"{cond}: CPU run device", cpu["config"]["device"], "cpu")

    if args.rerun:
        print("== 9. GLaDOS re-runs vs stored runs")
        rr = Path(args.rerun)
        for f in sorted(rr.glob("*.json")):
            if f.name == "check.json":
                continue
            r = load(f)
            cond = r["condition"]
            ref = runs[(s05, cond)]
            k = len(r["passages"])
            refp = ref["passages"][:k]
            pa = [q["prediction"] for p in r["passages"] for q in p["questions"]]
            pb = [q["prediction"] for p in refp for q in p["questions"]]
            same = sum(x == y for x, y in zip(pa, pb))
            agg = {m: sum(q[m] for p in r["passages"] for q in p["questions"]) / len(pa) for m in M}
            ref_agg = {m: sum(q[m] for p in refp for q in p["questions"]) / len(pb) for m in M}
            info = {"file": f.name, "passages": k, "identical_predictions": f"{same}/{len(pa)}",
                    "rerun": {m: round(agg[m], 3) for m in M}, "stored_same_passages": {m: round(ref_agg[m], 3) for m in M}}
            if cond in "CE":
                info["identical_self_edits"] = sum(p["self_edit_raw"] == q["self_edit_raw"] for p, q in zip(r["passages"], refp))
            if cond in "BCE":
                info["loss_last_rerun"] = [p.get("loss_last") for p in r["passages"]]
                info["loss_last_stored"] = [p.get("loss_last") for p in refp]
                info["base_restored"] = all(p.get("base_restored", True) for p in r["passages"])
            print("RERUN", json.dumps(info))
            LOG.append({"rerun": info})
            if cond in "AD":
                check(f"re-run {cond}: identical predictions", same, len(pb))

    print("== robustness: F1 intervals with bootstrap seed 1 (should be close to the seed-0 ones)")
    for k, v in robust.items():
        print("  ", k, v)
    print(f"\n{len(LOG)} entries, {len(FAIL)} mismatches")
    for f in FAIL:
        print("   MISMATCH:", f)
    if args.out:
        Path(args.out).write_text(json.dumps({"log": LOG, "robust_seed1": robust, "fail": FAIL}, indent=1), encoding="utf-8")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
