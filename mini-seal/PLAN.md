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
