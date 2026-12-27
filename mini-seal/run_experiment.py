"""Run one Mini-SEAL condition and save per-question results to results/<model>_<condition>.json.

Conditions (see PLAN.md):
  A  base model, closed-book (no passage, no training)
  B  LoRA fine-tune on the raw passage, then closed-book
  C  model writes a self-edit ("implications"), LoRA fine-tune on it, then closed-book
  D  passage in the prompt, no training (upper bound)
  E  like C, but the self-edits were written by the writer after one ReST-EM round (run rest_em.py first)

Examples:
  .venv\\Scripts\\python.exe run_experiment.py --condition A
  .venv\\Scripts\\python.exe run_experiment.py --condition C --limit 5      (smoke test on 5 passages)
"""
import argparse
import json
import os
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Models and datasets are cached inside the project, in a folder ignored by git.
os.environ.setdefault("HF_HOME", str(ROOT / "_cache"))
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
# Transformers can fetch optimized "hub kernels" (code) for training on CUDA; keep to plain PyTorch.
os.environ.setdefault("USE_HUB_KERNELS", "NO")

import torch  # noqa: E402

from mini_seal import metrics  # noqa: E402
from mini_seal.data import load_squad_passages  # noqa: E402
from mini_seal.model import (answer_questions, fingerprint, load_model, pick_device,  # noqa: E402
                             restore_base, train_lora, write_self_edit)
from mini_seal.selfedit import parse_self_edit  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--condition", required=True, choices=["A", "B", "C", "D", "E"])
    ap.add_argument("--model", default="Qwen/Qwen2.5-0.5B-Instruct")
    ap.add_argument("--n-passages", type=int, default=40)
    ap.add_argument("--max-questions", type=int, default=5)
    ap.add_argument("--limit", type=int, default=0, help="only run the first K selected passages (smoke test)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--alpha", type=int, default=32)
    ap.add_argument("--max-grad-norm", type=float, default=0.0,
                    help="gradient clipping norm; 0 (default, the setting chosen on the smoke test) disables it")
    ap.add_argument("--device", default=None, help="cuda or cpu (default: cuda if available)")
    ap.add_argument("--dtype", default="float32", choices=["float32", "bfloat16"], help="weights dtype of the base model")
    ap.add_argument("--self-edits", default=None,
                    help="condition E: JSON {passage_id: self-edit} written by rest_em.py (default: results/<model>_E_selfedits.json)")
    ap.add_argument("--tag", default="", help="extra suffix for the output file name (e.g. a smoke-test variant)")
    args = ap.parse_args()

    device = args.device or pick_device()
    passages = load_squad_passages(n=args.n_passages, max_questions=args.max_questions, seed=args.seed)
    if args.limit:
        passages = passages[: args.limit]

    print(f"[mini-seal] condition={args.condition} model={args.model} device={device} passages={len(passages)}",
          flush=True)
    self_edits = None
    if args.condition == "E":
        se_path = Path(args.self_edits) if args.self_edits else ROOT / "results" / f"{args.model.split('/')[-1]}_E_selfedits.json"
        self_edits = json.loads(se_path.read_text(encoding="utf-8"))
    tok, model = load_model(args.model, device, args.dtype)
    base_fp = fingerprint(tok, model)

    rows = []
    all_scores = []
    t_start = time.time()
    for k, p in enumerate(passages, 1):
        t0 = time.time()
        row = {"passage_id": p["passage_id"], "title": p["title"]}
        cond = args.condition
        if cond == "A":
            preds = answer_questions(tok, model, p["questions"])
        elif cond == "D":
            preds = answer_questions(tok, model, p["questions"], passage=p["context"])
        else:
            if cond == "B":
                texts = [p["context"]]
            else:  # C: the model writes its own self-edit now; E: written beforehand by the ReST-EM-updated writer
                if cond == "E":
                    raw = self_edits[p["passage_id"]]
                else:
                    raw = write_self_edit(tok, model, p["title"], p["context"], seed=args.seed + k)
                texts = parse_self_edit(raw)
                row["self_edit_raw"] = raw
                row["self_edit_lines"] = len(texts)
                if not texts:  # nothing usable: fall back to training on nothing -> same as base
                    texts = []
            if texts:
                peft_model, losses = train_lora(tok, model, texts, epochs=args.epochs, lr=args.lr,
                                                rank=args.rank, alpha=args.alpha, seed=args.seed + k,
                                                max_grad_norm=args.max_grad_norm)
                row["train_steps"] = len(losses)
                row["loss_first"] = losses[0]
                row["loss_last"] = losses[-1]
                preds = answer_questions(tok, peft_model, p["questions"])
                model = restore_base(peft_model)
                fp = fingerprint(tok, model)
                row["base_restored"] = abs(fp - base_fp) < 1e-4
                if not row["base_restored"]:
                    sys.exit(f"ERROR: base model was not restored after passage {k} ({fp} vs {base_fp})")
            else:
                row["train_steps"] = 0
                preds = answer_questions(tok, model, p["questions"])

        qrows = []
        for q, pred in zip(p["questions"], preds):
            s = metrics.score(pred, q["answers"])
            all_scores.append(s)
            qrows.append({"id": q["id"], "question": q["question"], "answers": q["answers"],
                          "prediction": pred, **s})
        row["questions"] = qrows
        row["seconds"] = round(time.time() - t0, 1)
        rows.append(row)
        agg = metrics.aggregate(all_scores)
        print(f"  [{k}/{len(passages)}] {p['title'][:30]:30s} {row['seconds']:6.1f}s  "
              f"running EM={agg['em']:.3f} contains={agg['contains']:.3f} F1={agg['f1']:.3f}", flush=True)

    summary = metrics.aggregate(all_scores)
    result = {
        "condition": args.condition,
        "config": vars(args) | {"device": device},
        "environment": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "cuda_available": torch.cuda.is_available(),
            "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
            "platform": platform.platform(),
        },
        "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "total_seconds": round(time.time() - t_start, 1),
        "summary": summary,
        "passages": rows,
    }
    out_dir = ROOT / "results"
    out_dir.mkdir(exist_ok=True)
    short = args.model.split("/")[-1]
    suffix = f"_smoke{args.limit}" if args.limit else ""
    if args.tag:
        suffix += "_" + "".join(ch if ch.isalnum() or ch in "-." else "-" for ch in args.tag)
    out = out_dir / f"{short}_{args.condition}{suffix}.json"
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"[mini-seal] done: EM={summary['em']:.3f} contains={summary['contains']:.3f} "
          f"F1={summary['f1']:.3f} n={summary['n']} -> {out.relative_to(ROOT)}", flush=True)


if __name__ == "__main__":
    main()
