# Mini-SEAL: a small-scale replication of "Self-Adapting Language Models" on a laptop GPU

**Goal.** Reproduce, at small scale, the knowledge-incorporation experiment of SEAL (Zweiger et al., MIT, 2025):
a language model writes its own training data ("self-edits") from a new passage, fine-tunes on it, and is then
tested on questions about that passage **without seeing it**. Everything runs on one laptop GPU
(NVIDIA RTX 4050, 6 GB) and is fully reproducible.

**Why.** To learn the method hands-on and show the result to a professor working on a related project.
Written in English so it can be shared as-is.

## Sources (read before starting)

- Paper: https://arxiv.org/abs/2506.10943 (Self-Adapting Language Models)
- Code: https://github.com/Continual-Intelligence/SEAL (MIT license, reuse with credit)
- MIT News: https://news.mit.edu/2025/teaching-large-language-models-how-absorb-new-knowledge-1112

## Setup (fits in 6 GB)

- Model: Qwen2.5-0.5B-Instruct (Apache-2.0). If it fits comfortably, repeat with Qwen2.5-1.5B-Instruct.
- Fine-tuning: LoRA (PEFT), small rank, a few epochs per passage, reset to the base model before each passage.
- Data: 30-50 passages with questions from SQuAD v1.1 (CC BY-SA 4.0). Fixed random seed, list of IDs saved.
- Metric: answer correctness (normalized exact match / contains-answer) and token F1, closed-book (no passage in the prompt).
- Environment: Python venv inside this folder (`.venv`). If PyTorch has no CUDA wheel for Python 3.14, use Python 3.12
  for this project only. Models and datasets are downloaded to a folder ignored by git.

## Conditions to compare

| # | Condition | What the model is trained on before answering |
|---|---|---|
| A | Base model | Nothing (closed-book baseline) |
| B | Passage only | The raw passage |
| C | Self-edit (SEAL-style) | "Implications" the model itself wrote from the passage |
| D | Passage in context (upper bound) | No training; the passage is in the prompt |
| E (optional) | Self-edit + 1 round of selection | Generate N self-edits, keep the ones that improved accuracy, fine-tune the generator on them (one ReST-EM round, the RL method used in SEAL), then repeat C |

## Steps (two weekend sessions)

**Saturday**
1. Create the venv, install torch (CUDA), transformers, peft, datasets; check the GPU is used.
2. Data loader + evaluation function + tests (tests/ with python -m unittest).
3. Run A and D on all passages; save results to results/*.json.
4. Implement B and C (LoRA train → evaluate → reset), run on 5 passages as a smoke test.

**Sunday**
5. Run B and C on all passages; E only if time allows.
6. `make_report.py`: table + bar chart (PNG) from results/*.json.
7. README.md: question, method, results (real numbers only), limitations (small model, small sample, no full RL loop if E was skipped), how to reproduce, credits/licenses.

## Rules

- Real numbers only. If something could not be run, say so.
- Do not claim to match the paper's scale; this is a learning replication.
- Credit SEAL authors and the MIT-licensed code if any of it is reused.

## Daily log

- 2026-12-23: plan written. Not started.
- 2026-12-26 (Saturday, session 1):
  - venv with Python 3.14.6, torch 2.16.0, transformers 5.27.1, peft 0.22.0, datasets 5.2.0 (all from PyPI).
    **No GPU:** the PyPI torch wheel for Windows is CPU-only (`2.16.0+cpu`); the CUDA build is only on
    download.pytorch.org, which is outside this lab's "PyPI only" rule. Everything today ran on CPU (fast enough
    for 0.5B: ~6 s per passage for A/D, ~15-20 s for B, ~35-90 s for C).
  - Code: `mini_seal/` (metrics, data selection, self-edit prompt/parsing, model + LoRA), `run_experiment.py`,
    `run_batch.ps1`, `make_report.py`; 13 unit tests pass (`python -m unittest`).
  - Selection: 40 SQuAD v1.1 validation passages with >= 4 questions, seed 42, up to 5 questions each = 189 questions.
  - Full runs: A (closed-book) EM 0.026 / contains 0.053 / F1 0.119; D (passage in context) EM 0.534 / contains 0.651 / F1 0.652.
  - Smoke runs, first 5 passages (25 questions), LoRA r=16, alpha=32, lr 1e-3, 5 epochs, batch 1:
    | Run | EM | Contains | F1 |
    |---|---|---|---|
    | A on the same 5 passages | 0.000 | 0.000 | 0.026 |
    | B, no grad clipping | 0.080 | 0.200 | 0.231 |
    | B, grad clipping 1.0 | 0.040 | 0.120 | 0.168 |
    | C, no grad clipping | 0.080 | 0.200 | 0.175 |
    | C, grad clipping 1.0 | 0.000 | 0.040 | 0.037 |
    | D on the same 5 passages | 0.440 | 0.520 | 0.566 |
  - Observations (5 passages only, not conclusions): the 0.5B model often copies the passage instead of writing
    implications, and some generated implications are wrong (e.g. invents who scored). Without clipping one passage
    diverged (loss 6.3 -> 12.2); with clipping training is too slow to memorize in 5 epochs.
    The base model is restored exactly after every LoRA run (fixed-sentence loss check, all True).
  - Next (Sunday): pick ONE training setting for both B and C (try 10 epochs with clipping 1.0 on the 5 smoke
    passages; else no clipping), say it was chosen on those 5 passages, run B and C on all 40, `make_report.py`,
    final README. 1.5B model and condition E only if time allows (CPU is ~3x slower for 1.5B).
