# GLaDOS test report: Mini-SEAL

- **Date:** 2026-12-26 local evening (2026-12-27 UTC)
- **Tester:** GLaDOS (independent of the author; GLaDOS does not change project code)
- **Scope:** code, tests, every number in `README.md` and `results/summary.md`, a real re-run of part of the
  experiment on the same laptop GPU, regeneration of the report, and the publishing checklist
  (honesty, credits, personal data, `.gitignore`).

## Verdict (round 1): ✅ publishable (final verdict after round 2 at the end of this file)

All 410 checks passed: every number in the README and in `results/summary.md` matches what was recalculated from
`results/*.json`. The GPU re-runs reproduce the stored runs exactly: same predictions, same self-edits, same
training losses. `make_report.py` regenerates `summary.md` and `summary.png` byte for byte. The README states its
limitations and credits its sources. There are no red or orange findings. The yellow items below are small
improvements and do not block publishing.

## What was run

| Step | Command (from the project folder) | Output |
|---|---|---|
| Unit tests | `.venv\Scripts\python.exe -m unittest` | 27 tests, OK |
| Coverage | `python -m pytest --cov=mini_seal --cov=make_report --cov=analyze_selfedits tests` | see below |
| Property tests (hypothesis) | `python -m pytest _logs\glados_props.py` (7 properties, ~2,500 random cases) | 7 passed |
| Lint | `ruff check` (project config) and `ruff check --select E,F,W,B,S,UP,SIM` | style only, no bugs |
| Security | `bandit -r mini_seal *.py` | 0 high; 5 medium (B615, see Y1); 6 low (B311 `random` for seeding, B101 `assert`) |
| Number audit | `python glados_check.py --rerun results\glados --out results\glados\check.json` | 410 checks, 0 mismatches (`results/glados/check_output.txt`) |
| Re-run on GPU | `run_experiment.py --condition A/D --tag glados` (full); `--condition B/C --limit 5 --tag glados` (default setting) | `results/glados/*.json` |
| Report regeneration | `make_report.py --results-dir <copy of results>` (and `--include-smoke` on a copy of `results/smoke`) | SHA-256 identical to the stored files |
| Git hygiene | `git status --short --ignored .`, `git check-ignore -v ...` | heavy folders ignored; ~1.7 MB to publish |

Hardware for the re-run: the same RTX 4050 Laptop GPU, torch 2.16.0+cu132, `USE_HUB_KERNELS=NO`.

## Coverage

| Module | Statements | Coverage | Not covered |
|---|---|---|---|
| `mini_seal/metrics.py` | 40 | 98% | — |
| `mini_seal/selfedit.py` | 22 | 95% | — |
| `mini_seal/data.py` | 35 | 83% | dataset download wrappers |
| `make_report.py` | 130 | 65% | `plot()` and `main()` (checked instead by regenerating the report) |
| `analyze_selfedits.py` | 49 | 49% | `main()` (its numbers were recalculated by `glados_check.py`) |
| `mini_seal/model.py` | 106 | 0% | GPU and model code (checked instead by the exact GPU re-runs) |
| **Total** | 382 | **52%** | |

## Chambers (what was tested and the result)

| # | Hypothesis / attack | Result |
|---|---|---|
| 1 | The stored per-question scores are wrong (scorer bug) | Re-scored all 1,701 stored predictions with an independent SQuAD v1.1 scorer: 0 differences ✅ |
| 2 | The summaries do not match the per-question records | `summary` = mean of questions for all 9 runs; n = 189, 40 passages, 189 unique ids, same ids and order in every run ✅ |
| 3 | The README or summary.md numbers do not match the files | 63 numbers in the main tables, all 99 paired-difference numbers in summary.md (diff + CI, 3 metrics, 11 pairs) and the 24 paired-F1 numbers quoted in the README: all match ✅ |
| 4 | The intervals only hold for bootstrap seed 0 | With seed 1 every F1 interval moves by ≤ 0.008. One conclusion depends on the seed: Y2 🟡 |
| 5 | The side claims ("39 of 189 longer than 15 words", "67 empty", "15 empty", "3 of 189", "29 of 72", self-edit line counts and 8-gram overlap) are invented | All recalculated from the run files; the 8-gram overlap was recalculated with GLaDOS's own code and SQuAD from the local cache ✅ |
| 6 | The configs differ from what the README says | All B/C/E runs: 5 epochs, lr 1e-3, no clipping, r=16, alpha=32, seed 42, cuda; 1.5B bfloat16, 0.5B float32 ✅ |
| 7 | The adapters are left in the model (contamination between passages) | `base_restored` is True for all 40 trained passages in every B/C/E run, and in the re-runs ✅ |
| 8 | E is not "C with another writer" | E used exactly the texts in `E_selfedits.json`, and none of them equals the C self-edit. The ReST-EM log has 24 training passages, all disjoint from the 40 evaluation passages, 72 samples and 29 kept; `kept == (reward > 0)` holds everywhere ✅ |
| 9 | The setting choice (smoke table) is misreported | All 6 smoke runs match the README table (5 passages / 25 questions, CPU, stated epochs and clipping); they are the first 5 of the 40; "5 ep, no clip" has the best mean F1 over B and C ✅ |
| 10 | "A and D gave the same 189 predictions on CPU and GPU" | True for both ✅ |
| 11 | **Re-run** A and D (full, GPU) | 189/189 identical predictions each; EM/contains/F1 identical ✅ |
| 12 | **Re-run** B and C, first 5 passages, default setting (GPU) | B: 25/25 identical predictions, identical final losses. C: 5/5 identical self-edits, 25/25 identical predictions, identical losses ✅ |
| 13 | `make_report.py` does not regenerate what was published | `summary.md` + `summary.png` (main and smoke) byte-identical ✅ |
| 14 | Random and odd inputs break the metrics, the self-edit parser, the passage selection or the bootstrap (hypothesis) | Scores stay in [0, 1]; EM=1 implies F1=1; normalization is idempotent; the parser keeps lines of at least 4 words, no duplicates, at most 20 lines; the selection is deterministic and disjoint; the bootstrap CI stays inside the range of the group means; a run paired with itself gives exactly 0 ✅ |
| 15 | The README claims something that was not measured | No. Every claim is traced to a file or to this audit; the comparison with the paper is stated as a difference in scale, not as a contradiction ✅ |
| 16 | Limitations are missing | The README lists all of them: tuning on 5 of the 40 passages, small sample and one seed, fp32 vs bf16, E only at 0.5B, a single ReST-EM round instead of the full RL loop, and implications-only training ✅ |
| 17 | Credits and licenses are missing | SEAL paper (arXiv 2506.10943), official code (MIT, nothing copied), Qwen2.5 (Apache-2.0), SQuAD v1.1 (CC BY-SA 4.0, with a note that the result files contain SQuAD questions and answers), and the libraries ✅ |
| 18 | Personal data leaks | No Windows user paths, emails, tokens or work names in any file that would be published (results JSON only has `platform: Windows-11-...`) ✅ |
| 19 | Heavy files are not ignored | `_cache/` (4.5 GB), `.venv/`, `_logs/`, `_to_delete/` and `__pycache__/` are ignored; the largest publishable file is 106 KB ✅ |

## README number vs recalculated vs re-run (Qwen2.5-0.5B-Instruct unless stated)

| Number in README | README | Recalculated from files | Re-run by GLaDOS (GPU) |
|---|---|---|---|
| A: EM / contains / F1 | 0.026 / 0.053 / 0.119 | 0.026 / 0.053 / 0.119 | 0.026 / 0.053 / 0.119 (189/189 same predictions) |
| D: EM / contains / F1 | 0.534 / 0.651 / 0.652 | 0.534 / 0.651 / 0.652 | 0.534 / 0.651 / 0.652 (189/189 same) |
| B: EM / contains / F1 | 0.116 / 0.317 / 0.274 | 0.116 / 0.317 / 0.274 | first 5 passages: 0.080 / 0.200 / 0.231 = stored first 5 (25/25 same) |
| C: EM / contains / F1 | 0.058 / 0.122 / 0.107 | 0.058 / 0.122 / 0.107 | first 5 passages: 0.120 / 0.200 / 0.173 = stored first 5 (25/25 same, same self-edits) |
| E: EM / contains / F1 | 0.069 / 0.212 / 0.179 | 0.069 / 0.212 / 0.179 | not re-run (needs the full ReST-EM round) |
| All contains / F1 CIs, both models | as in table | identical (same algorithm re-written) | — |
| 1.5B A / B / C / D F1 | 0.185 / 0.391 / 0.242 / 0.835 | identical | not re-run |
| B−A F1 | +0.155 [+0.104, +0.202] | identical | — |
| C−A F1 | −0.013 [−0.071, +0.050] | identical | — |
| C−B F1 | −0.167 [−0.242, −0.098] | identical | — |
| E−C F1 / contains | +0.072 [+0.021, +0.121] / +0.090 | identical | — |
| E−A F1 | +0.059 [+0.007, +0.113] | identical | — |
| 1.5B B−A / C−A / C−B F1 | +0.206 / +0.057 / −0.149 (+ CIs) | identical | — |
| Long B answers (>15 words), A, 1.5B B | 39 / 2 / 3 of 189 | 39 / 2 / 3 | — |
| Empty C answers 0.5B / 1.5B | 67 / 15 of 189 | 67 / 15 | — |
| ReST-EM kept | 29 of 72 (24 passages) | 29 of 72 (24, disjoint) | — |
| Self-edit lines C / E | 7.62 / 3.88 | 7.62 / 3.88 | — |
| 8-gram overlap C / E / kept / not kept / 1.5B C | 0.265 / 0.492 / 0.328 / 0.218 / 0.066 | identical (own code) | — |
| Smoke table (3 settings × B, C) | as in README | identical | B setting "5 ep, no clip" re-run on GPU = CPU smoke (25/25) |

## Findings

No 🔴 (blocking) or 🟠 (serious) findings.

| ID | Sev. | Finding | How to reproduce | Suggested fix (for the author) |
|---|---|---|---|---|
| Y1 | 🟡 | Versions are not pinned. The README install line is `pip install transformers peft datasets accelerate matplotlib` with no versions and there is no `requirements.txt`; the model and SQuAD are loaded without `revision=` (bandit B615, 5 places). A future Transformers 6 or a new model revision can change the numbers. The exact versions are only in PLAN.md and in each result's `environment`. | `.venv\Scripts\bandit.exe -r mini_seal` → B615; read "How to reproduce" | Add `requirements.txt` (from `pip freeze`: torch 2.16.0+cu132, transformers 5.27.1, peft 0.22.0, datasets 5.2.0, ...), and optionally pin the Hub revisions. |
| Y2 | 🟡 | The 1.5B sentence "C − A ... the paired F1 interval still includes 0" holds only for bootstrap seed 0: [−0.004, +0.112]. With seed 1 it is [+0.002, +0.114]. The statement is true as reported but borderline. | `python glados_check.py` → "robustness" block, line `Qwen2.5-1.5B-Instruct C-A F1 CI seed=1` | Say "the lower end of the interval is about 0 (borderline)" instead of a yes/no. |
| Y3 | 🟡 | C and E depend on the device. Self-edits are sampled, and CPU and GPU sample differently: the CPU smoke C run and the GPU full run agree on only 5 of 25 predictions on the same 5 passages (F1 0.175 vs 0.173). B (25/25), A and D (189/189) match across devices. The README says CPU "also works", so a CPU reproducer will get different C/E numbers. | `python glados_check.py` → `INFO smoke(cpu) vs full(gpu) ... C: identical predictions 5/25` | One line in Limitations: "C/E self-edits are sampled; CPU and GPU give different self-edits, so CPU runs of C/E will not match these files exactly." |
| Y4 | 🟡 nit | Minor wording and coverage gaps: (a) "confirms the base model is back exactly": the check is the fixed-sentence loss within 1e-4, not a weight comparison; (b) the self-edit parser also keeps at most 20 lines, which the Method section does not mention; (c) `.gitignore` does not cover `.coverage`, `.pytest_cache/`, `.hypothesis/`, `.ruff_cache/`; (d) `model.py` has 0% unit-test coverage (covered here only by the exact re-runs); (e) ruff style items only (3× `zip()` without `strict=`, long lines, unused `noqa` under the parent ruff config). | read `mini_seal/model.py` (`fingerprint`, tolerance in `run_experiment.py`), `mini_seal/selfedit.py` (`max_lines=20`); `ruff check` | Optional. |
| I1 | info | PLAN.md says the CUDA build of torch came from download.pytorch.org, outside the lab's "PyPI only" rule. It is documented openly and the README points to the official index. It is the Supervisor's decision, not a defect of the project. | PLAN.md, session 2 | — |

## Files added by GLaDOS

- `glados_check.py`: independent audit of every number (re-runnable, exit code 1 on any mismatch).
- `results/glados/`: re-run outputs (`*_glados.json`), `check.json`, `check_output.txt`.
- In `_logs/` (git-ignored): `glados_batch.ps1`, `glados_run_*.txt`, `glados_props.py` (hypothesis tests),
  regenerated report copies, pip and coverage logs.

No existing project file in `results/` or `_logs/` was modified (checked by modification times). Nothing was committed or
pushed.

## Round 2 (re-check after the author's fixes, 2026-12-26 local)

The author addressed Y1–Y4. GLaDOS re-checked them without changing any project code.

| What was checked | Result |
|---|---|
| `python -m unittest` | 32 tests, OK (27 before; the new `tests/test_model.py` uses a tiny random Qwen2, CPU only, no download) |
| Coverage (`pytest --cov`) | **73% total (was 52%)**; `mini_seal/model.py` **76% (was 0%)**; metrics 98%, selfedit 95%, data 83%, make_report 65%, analyze_selfedits 48% |
| bandit | Medium findings 5 → **0** (revisions pinned, B615 marked `nosec` with a reason); only low ones are left (`random` for seeding, `assert`) |
| `glados_check.py --rerun results\glados` | **410 checks, 0 mismatches** (`results/glados/check_output_r2.txt`). The README result tables and pairs did not change. The new Y2 numbers are correct: C−A at 1.5B is −0.004 with bootstrap seed 0 and +0.002 with seed 1 |
| Y1: pinned revisions = what is in the HF cache | `MODEL_REVISIONS` 0.5B `7ae5576…` and 1.5B `989aa79…`, and `SQUAD_REVISION` `7b6d24c…`, are exactly the `refs/main` and the only snapshot in `_cache/hub` (and the `datasets` cache folder for SQuAD). So the published runs used these commits ✅ |
| Y1: the pinned SQuAD gives the same data | `_logs/glados_r2_selection.py`, offline. All 9 run files have the same 40 passage ids, 189 question ids and gold answers as the pinned selection. The ReST-EM pool gives the same 24 training passages in the same order ✅ |
| Y1: the pinned model loads offline and gives the same output | `run_experiment.py --condition A --limit 3 --tag glados-r2` with `HF_HUB_OFFLINE=1`: 15/15 predictions identical to the stored A run ✅ |
| Y1: `requirements.txt` = the versions in the `.venv` | transformers 5.27.1, peft 0.22.0, datasets 5.2.0, accelerate 1.16.0, huggingface_hub 2.8.0, tokenizers 0.23.3, safetensors 0.8.0, numpy 2.5.5, matplotlib 3.11.2 all equal `pip freeze`. torch is installed from a local copy of the `2.16.0+cu132` wheel (inside the ignored `_cache/wheels`), the same version as the pin ✅ |
| Refactor in `model.py` (`sft_example`) | Same logic as before: the prompt is masked with −100 and truncated to `max_length`. Unit-tested ✅ |
| Y2, Y3, Y4 README text | True: "borderline" with both seeds; CPU vs GPU C = 5/25 (measured in round 1); the restore check is a loss within 1e-4, and the bit-for-bit check exists in `test_model.py`; the 20-line cap is now in the Method ✅ |
| `make_report.py` regeneration | `summary.md` / `summary.png` still byte-identical ✅ |
| PLAN.md | 0 non-ASCII bytes ✅ |
| `.gitignore` | Now also covers `.coverage`, `.pytest_cache/`, `.hypothesis/`, `.ruff_cache/`. Ignored: `.venv/`, `_cache/` (models, dataset, wheels), `_logs/`, `_to_delete/`, `__pycache__/` ✅ |
| What would be published (`git status --short --untracked-files=all`) | Code, tests, `requirements.txt`, README, PLAN, GLADOS.md, `glados_check.py` and `results/` (runs, smoke, cpu_session1, glados): **1.9 MB**, no model weights, no caches, no personal paths. GLaDOS removed two absolute cache paths that the datasets library had printed into its own `results/glados/check_output*.txt` ✅ |

### Round 2 findings

| ID | Sev. | Finding | Fix |
|---|---|---|---|
| Y5 | 🟡 nit | Limitations: "(A, B and D do match)" on CPU vs GPU. For B this was measured only on the 5 smoke passages (25/25); A and D on all 189. | Optional: "(A and D on all 189 questions, B on the 5 smoke passages)". |
| Y6 | 🟡 nit | In "What we see", item 5 has one very long source line (it renders fine on GitHub). | Optional. |

No 🔴 or 🟠 findings. Y1–Y4 from round 1 are fixed.

## Final verdict (round 2): ✅ publishable

All numbers reproduce, from the files and from real GPU re-runs. Versions and Hub revisions are pinned and
verified, and the README is accurate and states its limitations. The Supervisor decides whether `results/glados/` and
`glados_check.py` are published with the project; they contain no personal data.