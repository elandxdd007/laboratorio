# Mini-SEAL: a small-scale replication of "Self-Adapting Language Models"

> **Status: complete (weekend of 2026-12-26/27).** Conditions A-E were run on all 40 passages with
> Qwen2.5-0.5B-Instruct; conditions A-D were also run with Qwen2.5-1.5B-Instruct. This is a learning replication on
> one laptop; it does not claim to match the paper's scale or numbers.

**Question.** If a small language model writes its own training data ("self-edits") from a new passage and fine-tunes
on it, can it later answer questions about that passage *without seeing it*? This is the knowledge-incorporation
experiment of SEAL (Zweiger et al., MIT, 2025), reproduced at learning scale.

## Results

Qwen2.5-0.5B-Instruct, 40 SQuAD passages / 189 questions, closed-book except D. Mean over questions; the interval
is a 95% bootstrap over passages (from [`results/summary.md`](results/summary.md), built by `make_report.py`).

| Condition | What the model trained on | EM | Contains [95% CI] | F1 [95% CI] |
|---|---|---|---|---|
| A. Base | nothing | 0.026 | 0.053 [0.026, 0.089] | 0.119 [0.082, 0.160] |
| B. Passage | the raw passage | 0.116 | 0.317 [0.254, 0.380] | 0.274 [0.218, 0.329] |
| C. Self-edit | "implications" the base model wrote | 0.058 | 0.122 [0.063, 0.188] | 0.107 [0.062, 0.157] |
| E. Self-edit after 1 ReST-EM round | implications written by the updated writer | 0.069 | 0.212 [0.154, 0.275] | 0.179 [0.135, 0.223] |
| D. Passage in the prompt (upper bound) | nothing | 0.534 | 0.651 [0.570, 0.726] | 0.652 [0.589, 0.711] |

![Bar chart of EM, contains and F1 per condition](results/summary.png)

Paired differences on the same 189 questions (F1, 95% bootstrap over passages):
B - A **+0.155** [+0.104, +0.202]; C - A -0.013 [-0.071, +0.050]; C - B **-0.167** [-0.242, -0.098];
E - C **+0.072** [+0.021, +0.121]; E - A +0.059 [+0.007, +0.113]. All pairs, also for EM and contains, are in
[`results/summary.md`](results/summary.md).

**Qwen2.5-1.5B-Instruct** (bfloat16, same 40 passages / 189 questions, same training setting; E was not run):

| Condition | EM | Contains [95% CI] | F1 [95% CI] |
|---|---|---|---|
| A. Base | 0.090 | 0.127 [0.081, 0.176] | 0.185 [0.136, 0.237] |
| B. Passage | 0.249 | 0.349 [0.280, 0.422] | 0.391 [0.331, 0.456] |
| C. Self-edit | 0.132 | 0.217 [0.153, 0.283] | 0.242 [0.177, 0.310] |
| D. Passage in the prompt | 0.651 | 0.852 [0.784, 0.911] | 0.835 [0.780, 0.884] |

Paired F1 differences at 1.5B: B - A **+0.206** [+0.148, +0.262]; C - A +0.057 [-0.004, +0.112] (borderline:
the lower end is about 0, -0.004 with bootstrap seed 0 and +0.002 with seed 1); C - B **-0.149** [-0.234, -0.066].

### What we see (0.5B unless stated)

1. **Training on the raw passage (B) helped most.** F1 went from 0.119 to 0.274. Part of this is verbatim recall:
   39 of 189 B answers are longer than 15 words (2 for A), and "contains" rewards long answers that include the
   gold span.
2. **Self-edits written by the base model (C) did not help F1** (C - A interval includes 0) and were clearly worse
   than B. 67 of 189 C answers were empty: after fine-tuning on the short implication lines the model often
   answered nothing. Some implications are also factually wrong (e.g. one invented who scored), as noted in the smoke test.
3. **One round of ReST-EM (E) made the self-edits better** (E - C F1 +0.072, contains +0.090), but E is still below
   B. What the round rewarded at this scale was *closer copying*: the updated writer writes fewer, longer lines
   (3.88 vs 7.62 per self-edit) whose 8-word windows overlap the passage much more (0.492 vs 0.265); the self-edits
   kept during the round already looked like that (0.328 overlap vs 0.218 for the rejected ones). Source:
   [`results/selfedit_analysis.md`](results/selfedit_analysis.md).
4. The gap to D (passage in the prompt) stays large for every fine-tuning condition.
5. **At 1.5B the picture is the same, a bit better for C:** C now sits above A on every metric, but the F1 gain is
   borderline (the lower end of the paired interval is about 0: -0.004 with bootstrap seed 0, +0.002 with seed 1).
   C has fewer empty answers (15 of 189) and is still clearly below B. The 1.5B model's implications copy much less of the passage (8-gram overlap 0.066 vs 0.265 at 0.5B). B's gain at 1.5B is not
   driven by long copied answers (3 of 189 longer than 15 words).

The paper, with Qwen2.5-7B and a larger setup, reports the opposite ordering: model-written implications help more
than the raw passage, and RL-trained self-edits help most. Our condition C trains on the implications only, a
0.5B model writes weak implications, and our RL is a single small round, so these results do not contradict the
paper; they show that at this scale the effect is not there yet.

## Method

- Model: [Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) (Apache-2.0), float32;
  [Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) (Apache-2.0) in bfloat16 so it fits the
  6 GB GPU (LoRA adapters stay float32).
- Data: 40 passages from the [SQuAD v1.1](https://rajpurkar.github.io/SQuAD-explorer/) validation set
  (CC BY-SA 4.0), each with at least 4 questions; seed 42; up to 5 questions per passage = 189 questions.
- Exact versions: the libraries are pinned in [`requirements.txt`](requirements.txt), and the Hugging Face Hub
  commits of both models and of SQuAD are pinned in the code (`MODEL_REVISIONS` in `mini_seal/model.py`,
  `SQUAD_REVISION` in `mini_seal/data.py`).
- Metrics (SQuAD normalization): exact match, "contains the gold answer" (whole words), token F1. Greedy decoding,
  short-answer system prompt. Closed-book: the passage is not in the prompt, except in condition D.
- Inner update (B, C, E): fresh LoRA adapters per passage (r=16, alpha=32, all attention + MLP projections),
  AdamW lr 1e-3, **5 epochs, no gradient clipping**, batch 1, plain causal-LM loss. After each passage the adapters
  are removed without merging; to check that the base model is back, the loss on a fixed sentence is compared
  with the base model's before any training and must match within 1e-4 (it did, for every passage). The weights
  are not compared one by one in the runs; a unit test on a tiny model checks that they come back bit for bit.
- Self-edit (C): the model reads the title and passage and writes "implications", one per line (sampling,
  temperature 0.7, top-p 0.9, up to 320 tokens; our own wording of the paper's format). Lines shorter than 4 words,
  headers and duplicates are dropped, and at most the first 20 lines are kept; each remaining line is one
  training example.
- **Choice of the training setting.** Three settings were tried on the first 5 evaluation passages (25 questions),
  on CPU ([`results/smoke/summary.md`](results/smoke/summary.md)); the one with the best mean F1 over B and C was
  kept for everything else:

  | Setting | B: EM / contains / F1 | C: EM / contains / F1 |
  |---|---|---|
  | 5 epochs, clip 1.0 | 0.040 / 0.120 / 0.168 | 0.000 / 0.040 / 0.037 |
  | **5 epochs, no clip (chosen)** | 0.080 / 0.200 / 0.231 | 0.080 / 0.200 / 0.175 |
  | 10 epochs, clip 1.0 | 0.160 / 0.240 / 0.231 | 0.000 / 0.160 / 0.053 |

  Those 5 passages are also part of the 40 evaluation passages, so the setting was tuned on 13% of the test data.
- **E: one round of ReST-EM**, the RL method used in SEAL ([`rest_em.py`](rest_em.py)). 24 *other* SQuAD
  validation passages (disjoint from the 40, checked in code) were used for training the writer. For each one the
  model sampled 3 self-edits; each was applied with the inner update above and scored by the passage's questions.
  Reward = F1 after the update minus base F1. The 29 of 72 self-edits with reward > 0 were used to fine-tune the
  writer (LoRA, lr 3e-4, 2 epochs, gradient clipping 1.0, loss on the self-edit tokens only, then merged). The updated writer then wrote one
  self-edit per evaluation passage with the same seeds as C, and the **original** base model was fine-tuned on them
  and evaluated exactly like C. So E differs from C only in who wrote the self-edits. Log:
  `results/Qwen2.5-0.5B-Instruct_E_restem.json`.

## Limitations

- Small models (0.5B, 1.5B) instead of the paper's 7B; 40 passages and 189 questions; one seed. The intervals above
  are wide.
- The training setting was chosen by looking at 5 of the 40 evaluation passages.
- Condition E is a single, small ReST-EM round (24 passages x 3 samples), not SEAL's full RL loop.
- C and E train on the implications only, without the passage.
- "Contains" is lenient with long answers; F1 penalizes them. Read both.
- The 1.5B runs use bfloat16 weights while the 0.5B runs use float32.
- Hardware: the 5-passage setting search ran on CPU; all full runs ran on the laptop GPU (RTX 4050, 6 GB) with
  PyTorch 2.16.0+cu132. A and D were run on both and gave the same 189 predictions
  ([`results/cpu_session1/`](results/cpu_session1/)), and B gives the same predictions on the smoke passages.
- C and E *sample* their self-edits, and CPU and GPU sample differently: on the 5 smoke passages the CPU and GPU
  runs of C agree on only 5 of 25 predictions. Re-running C or E on CPU will therefore give different numbers
  from the files here (A and D match on all 189 questions, B on the 5 smoke passages). The full-run numbers are from the GPU.

## How to reproduce (Windows)

```powershell
python -m venv .venv
# exact versions; torch 2.16.0+cu132 comes from the official PyTorch index named in the file
# (CPU only: see the comment at the top of requirements.txt; several times slower, C/E numbers will differ)
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m unittest                          # unit tests, no download needed
.venv\Scripts\python.exe run_experiment.py --condition A      # also B, C, D; --limit 5 for a smoke test
.venv\Scripts\python.exe rest_em.py                           # ReST-EM round, writes the E self-edits
.venv\Scripts\python.exe run_experiment.py --condition E
.venv\Scripts\python.exe run_experiment.py --condition B --model Qwen/Qwen2.5-1.5B-Instruct --dtype bfloat16
.venv\Scripts\python.exe make_report.py                       # results/summary.md + results/summary.png
.venv\Scripts\python.exe analyze_selfedits.py                 # results/selfedit_analysis.md
```

`run_batch.ps1` runs several conditions in a row and logs each one to `_logs\`. The model and SQuAD are downloaded
from Hugging Face into `_cache\` (not uploaded). Each run writes `results/<model>_<condition>.json` with every
question, prediction, score, training loss and self-edit text. The scripts set `USE_HUB_KERNELS=NO` so Transformers
does not download optimized kernels from the Hub at training time; everything runs on plain PyTorch.

## Credits and licenses

- SEAL paper: Zweiger, Pari, Guo, Akyürek, Kim, Agrawal, *Self-Adapting Language Models*,
  [arXiv:2506.10943](https://arxiv.org/abs/2506.10943); official code
  [Continual-Intelligence/SEAL](https://github.com/Continual-Intelligence/SEAL) (MIT). No code was copied from it;
  the self-edit prompt and the ReST-EM round here are our own small re-implementation of what the paper describes.
- [MIT News article](https://news.mit.edu/2025/teaching-large-language-models-how-absorb-new-knowledge-1112).
- SQuAD v1.1, Rajpurkar et al. 2016 (CC BY-SA 4.0). The result files include SQuAD passages' questions and answers
  under that license.
- Qwen2.5-0.5B-Instruct and Qwen2.5-1.5B-Instruct by the Qwen team (Apache-2.0). Libraries: PyTorch (BSD),
  Transformers, PEFT, Datasets, Accelerate (Apache-2.0), Matplotlib (PSF-based).

## License

© 2026 elandxdd007. All rights reserved, except the third-party models, data and libraries listed above, which keep
their own licenses. The code is published so it can be read; ask before using it in a product.
