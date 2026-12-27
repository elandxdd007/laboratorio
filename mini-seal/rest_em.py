"""Condition E, step 1: one round of ReST-EM on the self-edit writer (the RL method used in SEAL), at small scale.

1. Pick training passages from SQuAD v1.1 validation that are DISJOINT from the 40 evaluation passages.
2. For each training passage, sample K self-edits. For each one: fine-tune fresh LoRA adapters on it (same inner
   update as condition C), answer the passage's questions closed-book, remove the adapters.
   Reward = mean token F1 after the update minus mean token F1 of the base model on the same questions.
3. Keep every self-edit with reward > 0 ("filter"), and fine-tune the writer on (prompt -> kept self-edit)
   with the loss on the self-edit tokens only ("M-step"); the adapters are merged into the writer.
4. The updated writer writes one self-edit per evaluation passage (same sampling seeds as condition C).

Outputs: results/<model>_E_restem.json (rewards and what was kept) and results/<model>_E_selfedits.json.
Step 2 is `run_experiment.py --condition E`, which fine-tunes the ORIGINAL base model on those self-edits and
evaluates it exactly like condition C. So E differs from C only in who wrote the self-edits.
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("HF_HOME", str(ROOT / "_cache"))
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
# Transformers can fetch optimized "hub kernels" (code) for training on CUDA; keep to plain PyTorch.
os.environ.setdefault("USE_HUB_KERNELS", "NO")

import torch  # noqa: E402

from mini_seal import metrics  # noqa: E402
from mini_seal.data import load_squad_passages, load_squad_train_pool  # noqa: E402
from mini_seal.model import (answer_questions, fingerprint, load_model, pick_device, restore_base,  # noqa: E402
                             self_edit_prompt, train_generator_sft, train_lora, write_self_edit)
from mini_seal.selfedit import parse_self_edit  # noqa: E402


def mean_f1(preds, questions):
    return metrics.aggregate([metrics.score(p, q["answers"]) for p, q in zip(preds, questions)])["f1"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="Qwen/Qwen2.5-0.5B-Instruct")
    ap.add_argument("--n-train", type=int, default=24, help="training passages (disjoint from evaluation)")
    ap.add_argument("--k", type=int, default=3, help="self-edits sampled per training passage")
    ap.add_argument("--n-passages", type=int, default=40, help="evaluation passages (same selection as A-D)")
    ap.add_argument("--max-questions", type=int, default=5)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--train-seed", type=int, default=1234, help="seed for choosing the training passages")
    # inner update: identical to conditions B and C
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--alpha", type=int, default=32)
    ap.add_argument("--max-grad-norm", type=float, default=0.0)
    # writer update (ReST-EM M-step)
    ap.add_argument("--gen-epochs", type=int, default=2)
    ap.add_argument("--gen-lr", type=float, default=3e-4)
    ap.add_argument("--device", default=None)
    args = ap.parse_args()

    device = args.device or pick_device()
    eval_passages = load_squad_passages(n=args.n_passages, max_questions=args.max_questions, seed=args.seed)
    eval_ids = [p["passage_id"] for p in eval_passages]
    train_passages = load_squad_train_pool(args.n_train, eval_ids, max_questions=args.max_questions,
                                           seed=args.train_seed)
    assert not set(eval_ids) & {p["passage_id"] for p in train_passages}
    assert not {p["context"] for p in eval_passages} & {p["context"] for p in train_passages}

    print(f"[rest-em] model={args.model} device={device} train={len(train_passages)} k={args.k} "
          f"eval={len(eval_passages)}", flush=True)
    tok, model = load_model(args.model, device)
    base_fp = fingerprint(tok, model)
    t_start = time.time()

    log_rows, pairs = [], []
    for j, p in enumerate(train_passages):
        base_reward = mean_f1(answer_questions(tok, model, p["questions"]), p["questions"])
        samples = []
        for s in range(args.k):
            raw = write_self_edit(tok, model, p["title"], p["context"], seed=10_000 + 100 * j + s)
            texts = parse_self_edit(raw)
            if texts:
                peft_model, _ = train_lora(tok, model, texts, epochs=args.epochs, lr=args.lr, rank=args.rank,
                                           alpha=args.alpha, seed=args.seed + j, max_grad_norm=args.max_grad_norm)
                f1 = mean_f1(answer_questions(tok, peft_model, p["questions"]), p["questions"])
                model = restore_base(peft_model)
                if abs(fingerprint(tok, model) - base_fp) >= 1e-4:
                    sys.exit(f"ERROR: base model not restored (train passage {j})")
            else:
                f1 = base_reward  # nothing usable to train on: no change, reward 0
            reward = f1 - base_reward
            kept = reward > 0
            samples.append({"seed": 10_000 + 100 * j + s, "lines": len(texts), "f1_after": f1,
                            "reward": reward, "kept": kept, "self_edit_raw": raw})
            if kept:
                pairs.append((self_edit_prompt(tok, p["title"], p["context"]), raw))
        log_rows.append({"passage_id": p["passage_id"], "title": p["title"], "base_f1": base_reward,
                         "samples": samples})
        print(f"  [{j + 1}/{len(train_passages)}] {p['title'][:28]:28s} base F1={base_reward:.3f} rewards="
              + " ".join(f"{x['reward']:+.2f}" for x in samples) + f"  kept so far={len(pairs)}", flush=True)

    short = args.model.split("/")[-1]
    out_dir = ROOT / "results"
    out_dir.mkdir(exist_ok=True)
    restem = {
        "config": vars(args) | {"device": device},
        "environment": {"torch": torch.__version__, "cuda_available": torch.cuda.is_available()},
        "n_samples": sum(len(r["samples"]) for r in log_rows),
        "n_kept": len(pairs),
        "train_passages": log_rows,
    }
    if not pairs:
        restem["finished_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        (out_dir / f"{short}_E_restem.json").write_text(json.dumps(restem, indent=1, ensure_ascii=False),
                                                        encoding="utf-8")
        sys.exit("[rest-em] no self-edit improved over the base model: nothing to train the writer on")

    print(f"[rest-em] M-step: fine-tuning the writer on {len(pairs)} kept self-edits", flush=True)
    model, gen_losses = train_generator_sft(tok, model, pairs, epochs=args.gen_epochs, lr=args.gen_lr,
                                            rank=args.rank, alpha=args.alpha, seed=args.seed)
    restem["writer_sft_losses"] = gen_losses

    self_edits = {}
    for k, p in enumerate(eval_passages, 1):  # same seeds as condition C
        self_edits[p["passage_id"]] = write_self_edit(tok, model, p["title"], p["context"], seed=args.seed + k)
        print(f"  eval self-edit {k}/{len(eval_passages)}", flush=True)

    restem["finished_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    restem["total_seconds"] = round(time.time() - t_start, 1)
    (out_dir / f"{short}_E_restem.json").write_text(json.dumps(restem, indent=1, ensure_ascii=False),
                                                    encoding="utf-8")
    (out_dir / f"{short}_E_selfedits.json").write_text(json.dumps(self_edits, indent=1, ensure_ascii=False),
                                                       encoding="utf-8")
    print(f"[rest-em] done: kept {len(pairs)}/{restem['n_samples']} self-edits -> "
          f"results/{short}_E_selfedits.json", flush=True)


if __name__ == "__main__":
    main()
