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
4. Implement B and C (LoRA train -> evaluate -> reset), run on 5 passages as a smoke test.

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
- 2026-12-26/27 (session 2):
  - Training setting chosen on the same 5 smoke passages (CPU): 10 epochs + clipping 1.0 helped B
    (EM/contains/F1 0.160/0.240/0.231) but hurt C (0.000/0.160/0.053), so by mean F1 over B and C the winner is
    **5 epochs, lr 1e-3, no clipping** (B 0.080/0.200/0.231, C 0.080/0.200/0.175). Now the default in
    `run_experiment.py`. Stated in the README that it was tuned on 5 of the 40 evaluation passages.
    All smoke runs are in `results/smoke/` (+ `summary.md`).
  - GPU: download.pytorch.org has torch 2.16.0+cu132 for Python 3.14 on Windows, installed in `.venv` from that
    index only (with its nvidia-* dependencies). Transformers 5 tried to fetch "hub kernels" (liger, needs triton)
    when training on CUDA; disabled with `USE_HUB_KERNELS=NO` in the scripts. A and D re-run on GPU give the same
    189 predictions as on CPU (CPU files kept in `results/cpu_session1/`).
  - Full runs, Qwen2.5-0.5B-Instruct, 40 passages / 189 questions (EM / contains / F1):
    A 0.026 / 0.053 / 0.119; B 0.116 / 0.317 / 0.274; C 0.058 / 0.122 / 0.107; D 0.534 / 0.651 / 0.652;
    E 0.069 / 0.212 / 0.179.
  - Condition E done (`rest_em.py`): one ReST-EM round on 24 passages disjoint from the 40, 3 self-edits each,
    29/72 kept (reward = F1 gain > 0), writer fine-tuned on them (LoRA, merged), then E = C with the new writer's
    self-edits on the original base model. E beats C (paired F1 +0.072 [+0.021, +0.121]) but stays below B.
    The new writer copies more of the passage (8-gram overlap 0.492 vs 0.265; `analyze_selfedits.py`).
  - Qwen2.5-1.5B-Instruct (bfloat16 to fit 6 GB), A-D: A 0.090 / 0.127 / 0.185; B 0.249 / 0.349 / 0.391;
    C 0.132 / 0.217 / 0.242; D 0.651 / 0.852 / 0.835. E not run for 1.5B.
  - `make_report.py`: tables with 95% passage-level bootstrap intervals, paired differences, bar chart.
    New `analyze_selfedits.py`. 27 unit tests pass. README final (status, results, limitations, credits, license).
  - Housekeeping: failed B/C logs (triton), a 2-passage GPU check and the first GPU A/D files (run with hub kernels
    on) moved to `_to_delete/`. The session-1 CPU log `_logs/run_A.txt` was overwritten by the new A run (the
    result JSON is kept); `_logs/cpu_session1_run_D.txt` keeps the CPU D log.
  - GLaDOS round 2 (4 yellow items, no re-runs): `requirements.txt` with the exact .venv versions; Hub commits of
    both Qwen models and SQuAD pinned in code (checked: same 40 passages, 189 questions and 24 ReST-EM passages);
    README wording on the borderline 1.5B C-A interval, the CPU/GPU difference for C/E, the 1e-4 loss check and the
    20-line cap; tool caches in `.gitignore`; `tests/test_model.py` (tiny random Qwen2, no download). 32 tests pass.
