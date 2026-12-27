# Mini-SEAL: a small-scale replication of "Self-Adapting Language Models"

> **Status: in progress (weekend of 2026-12-26).** Code, tests and the two no-training conditions are done on all
> passages; the two fine-tuning conditions have only been smoke-tested on 5 passages. Final results come on Sunday.

**Question.** If a small language model writes its own training data ("self-edits") from a new passage and fine-tunes
on it, can it later answer questions about that passage *without seeing it*? This is the knowledge-incorporation
experiment of SEAL (Zweiger et al., MIT, 2025), reproduced at learning scale on a laptop.

## Method

- Model: [Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) (Apache-2.0).
- Data: 40 passages from the [SQuAD v1.1](https://rajpurkar.github.io/SQuAD-explorer/) validation set
  (CC BY-SA 4.0), each with at least 4 questions; seed 42; up to 5 questions per passage = 189 questions.
- Metrics (SQuAD normalization): exact match, "contains the gold answer", token F1. Closed-book: the passage is
  not in the prompt, except in condition D.
- Fine-tuning: fresh LoRA adapters per passage (r=16, alpha=32, all attention + MLP projections), AdamW lr 1e-3,
  5 epochs, batch 1; after each passage the adapters are removed and a fixed-sentence loss check confirms the
  base model is back exactly.

| # | Condition | What the model trains on before answering |
|---|---|---|
| A | Base model | Nothing |
| B | Passage only | The raw passage |
| C | Self-edit (SEAL-style) | "Implications" the model itself wrote from the passage |
| D | Passage in context (upper bound) | No training; the passage is in the prompt |

## Results so far (real runs, CPU)

Full runs, 40 passages / 189 questions:

| Condition | EM | Contains | F1 |
|---|---|---|---|
| A. Base, closed-book | 0.026 | 0.053 | 0.119 |
| D. Passage in context | 0.534 | 0.651 | 0.652 |

Smoke test, first 5 passages / 25 questions (too small to conclude anything):

| Condition | EM | Contains | F1 |
|---|---|---|---|
| A on the same passages | 0.000 | 0.000 | 0.026 |
| B, no gradient clipping | 0.080 | 0.200 | 0.231 |
| B, gradient clipping 1.0 | 0.040 | 0.120 | 0.168 |
| C, no gradient clipping | 0.080 | 0.200 | 0.175 |
| C, gradient clipping 1.0 | 0.000 | 0.040 | 0.037 |
| D on the same passages | 0.440 | 0.520 | 0.566 |

Early observation: the 0.5B model often copies the passage instead of writing implications, and some implications
it writes are false. The paper's gains come from RL training of the self-edit writer on a 7B model; this
replication has not done that step yet.

## How to reproduce (Windows)

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install torch transformers peft datasets accelerate matplotlib
.venv\Scripts\python.exe -m unittest                          # 13 unit tests, no download needed
.venv\Scripts\python.exe run_experiment.py --condition A      # also B, C, D; --limit 5 for a smoke test
.venv\Scripts\python.exe make_report.py                       # results/summary.md + results/summary.png
```

The model and SQuAD are downloaded from Hugging Face into `_cache/` (not uploaded). Each run writes
`results/<model>_<condition>.json` with every question, prediction, score, training loss and the self-edit text.

## Limitations

Small model, 40 passages, a single seed, CPU only (the PyPI build of PyTorch for Windows has no CUDA), no RL loop yet.
This is a learning replication; it does not claim to match the paper's scale or numbers.

## Credits and licenses

- SEAL paper: Zweiger, Pari, Guo, Akyürek, Kim, Agrawal, *Self-Adapting Language Models*,
  [arXiv:2506.10943](https://arxiv.org/abs/2506.10943); official code
  [Continual-Intelligence/SEAL](https://github.com/Continual-Intelligence/SEAL) (MIT). No code was copied from it;
  the self-edit prompt here is our own wording of the paper's "implications" format.
- [MIT News article](https://news.mit.edu/2025/teaching-large-language-models-how-absorb-new-knowledge-1112).
- SQuAD v1.1, Rajpurkar et al. 2016 (CC BY-SA 4.0). The result files include SQuAD questions and answers under that license.
- Qwen2.5-0.5B-Instruct by the Qwen team (Apache-2.0). Libraries: PyTorch (BSD), Transformers, PEFT, Datasets,
  Accelerate (Apache-2.0), Matplotlib (PSF-based).
