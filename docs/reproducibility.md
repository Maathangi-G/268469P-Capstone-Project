# Reproducibility guide (v1.0.0)

How to rebuild the environment, rerun every published result and check that the numbers match.
All commands run from the repository root with the virtual environment active. No step needs network
access after installation.

## 1. Environment used for the published results

Read from the development virtual environment on 15 December 2026 (`pip freeze`, `platform`), not
estimated.

| Item | Value |
| --- | --- |
| Operating system | Windows 11 Home 26H2, 64-bit (OS build 26300.9974) |
| Python | 3.14.7 (CPython, MSC v.1944, AMD64); pip 26.3 |
| pandas | 3.1.1 |
| numpy | 2.5.5 |
| scikit-learn | 1.10.0 (scipy 1.18.1) |
| ortools | 9.15.6755 (protobuf 6.33.6) |
| streamlit | 1.67.0 |
| pytest | 9.2.0 |
| CPU | AMD Ryzen 7 7435HS (3.10 GHz) |
| RAM | 32 GB (4800 MT/s) |
| GPU | NVIDIA RTX 4060 Laptop GPU (8 GB) present but **not used**: all computation is CPU-only. |

The full pinned list is in [`requirements.txt`](../requirements.txt) (49 packages; the editable
`agriflight` package itself is not pinned). `colorama` is Windows-only; on other systems `pip` may
resolve slightly differently.

## 2. Install

```powershell
git clone https://github.com/Maathangi-G/268469P-Capstone-Project.git
cd 268469P-Capstone-Project
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip==26.3
python -m pip install -r requirements.txt
python -m pip install -e ".[app,dev,optimizer,ml]"
python -m pip check          # expected: "No broken requirements found."
```

On macOS / Linux use `python3.14 -m venv .venv` and `source .venv/bin/activate`. The `utilisation`
extra (openpyxl) is only needed to read the private workbook; it is already in `requirements.txt`.

**Windows note:** Streamlit contains deeply nested files. If installation fails with a long-path
error, clone to a shorter folder or enable Windows long-path support.

## 3. Seeds and solver settings

| Where | Setting |
| --- | --- |
| Late-flight models (`agriflight.prediction.evaluate`) | `SEED = 42`: `random_state=42` for `LogisticRegression`, `HistGradientBoostingClassifier` and permutation importance; bootstrap generator `numpy.random.default_rng(42)`. |
| Late-flight evaluation design | earliest 70% of rows by planned date train (`TRAIN_FRACTION = 0.7`); `TimeSeriesSplit` with 4 folds for tuning; 2,000 paired bootstrap resamples (row-level and by planned date). |
| CP-SAT, November 2026 evaluation (`scripts/evaluate_november.py`) | `random_seed=42`, `num_workers=1`, `hint_from_baseline=True` (warm start), `fallback_to_baseline=False`, **`presolve=False`**. Whole month: `time_limit_s=300` over the three stages, run in a child process stopped after a 1,200 s wall-clock cap. Weekly (rolling horizon): `time_limit_s=60` per week. |
| CP-SAT, fictional comparison (`scripts/compare_schedulers.py`) | `random_seed=42`, `num_workers=1`, `time_limit_s=20` (defaults), presolve on. |
| Rule baseline | deterministic; no seed. |
| Utilisation analysis | deterministic; assumptions in `examples/utilisation/assumptions_example.json` (3 drones, 500 ha per drone-day, rain > 10 mm or wind > 30 km/h not flyable). |

**Caveat on the solver:** CP-SAT budgets are wall-clock time. With one worker and a fixed seed the
search is repeatable on the same machine, but a slower or busier machine can reach a different point
in the budget. Stages that are proved OPTIMAL give the same values anywhere; FEASIBLE or UNKNOWN
stages, and the runtimes, may differ.

## 4. Commands and expected results

Data: every command below reads only the public anonymised data in `data/shareable/` (and the
scenarios built from it in `data/shareable/scenarios/`). Outputs go to `reports/` (git-ignored) or to a
folder you name.

### 4.1 Test suite

```powershell
python -m pytest
```

Expected: **321 passed**, 0 failed, 0 skipped. About 2 minutes on the machine above (1 min 36 s in the fresh-clone check). Tests use
fictional fixtures only; they do not need `data/shareable/`.

### 4.2 Utilisation and plan-vs-actual

```powershell
python scripts/run_utilisation.py --shareable-dir data/shareable `
    --assumptions examples/utilisation/assumptions_example.json --output-dir <folder outside the repo>
python scripts/run_utilisation.py --shareable-dir data/shareable `
    --assumptions examples/utilisation/assumptions_example.json --plan-source plan --output-dir <folder outside the repo>
```

The script refuses to write inside the repository. Each run takes a few seconds. Expected output:

| Line | Expected |
| --- | --- |
| Flights used | 827 (issues: 0); weather units: 96 |
| Period | 2026-01-01..2026-11-30: 63719 ha flown, fleet utilisation **17.8%**, drones needed per working day **0.54** |
| On-plan rate | **53.6%** (tracker, the default) and **67.5%** (`--plan-source plan`) |

Method: [utilisation_analysis.md](utilisation_analysis.md).

### 4.3 Late-flight prediction

```powershell
python scripts/run_prediction.py
```

Writes `reports/prediction/` (metrics, confusion matrices, permutation importance, `summary.csv`,
`run_metadata.json`). About 4.5 minutes on the machine above (4 min 28 s in the fresh-clone check). Expected PR-AUC on the test period,
primary target (slip > 0 days), to 3 decimals:

| Plan source | Test rows (late) | B0 majority | B1 weather rule | Selected model (by training CV) | Its PR-AUC |
| --- | --- | --- | --- | --- | --- |
| plan | 139 (52) | 0.374 | 0.408 | M2 gradient boosting | **0.785** |
| tracker | 157 (22) | 0.140 | 0.128 | M1 logistic | **0.186** |

Post-hoc baseline B2 (overnight group, comparison only): plan 0.641, tracker 0.257. Every other figure,
including intervals and the slip > 2 and > 5 sensitivity analyses, is in
[late_flight_prediction.md](late_flight_prediction.md).

### 4.4 November 2026 scheduler evaluation

```powershell
python scripts/build_november_scenario.py      # optional: rebuilds data/shareable/scenarios/ (already committed)
python scripts/evaluate_november.py --time-limit 300 --week-limit 60 --month-cap 1200 --seed 42 --workers 1
```

Writes `reports/scheduling_nov2026/`. Runtime: **25-40 minutes** on the machine above: three
whole-month solves (5.5-12 minutes each; the model build and warm-start completion come on top of the
300 s solver budget) and three weekly solves of about 2 minutes each. The fresh-clone check took
36 min 20 s.
Note that the script's default `--month-cap` is 1800 s; the published run used 1200 s.

Expected (from `comparison.csv`):

| Fleet | Plan | Jobs in window (of 92) | Late jobs (days) | Drone-days | Road km / travel h |
| --- | --- | --- | --- | --- | --- |
| 2 crews × 3 drones | Recorded plan | 91 | 1 (9) | 26 | 4,145 / 78.20 |
| 2 crews × 3 drones | Rule baseline, CP-SAT month, CP-SAT weekly | 92 | 0 | 22 | 4,330 / 81.69 |
| 2 crews × 2 drones | Rule baseline, CP-SAT month, CP-SAT weekly | 92 | 0 | 22 | 4,330 / 81.69 |
| 3 crews × 3 drones | Recorded plan | 91 | 1 (9) | 26 | 4,145 / 78.20 |
| 3 crews × 3 drones | Rule baseline, CP-SAT weekly | 92 | 0 | 24 | 4,590 / 86.59 |
| 3 crews × 3 drones | CP-SAT month | no schedule within limits | | | |

No plan flies a job before its hard window start. In the published run every CP-SAT schedule returned
is identical to the rule baseline's.

**Known run-to-run difference (found in the fresh-clone check):** the CP-SAT weekly solve for
2 crews × 2 drones stops on a time limit, not a proof (week 1 stage 1 is FEASIBLE). In the fresh clone
it scheduled 48 jobs in week 1 instead of 47, and the final plan had 23 drone-days and 4,520 km /
85.28 h instead of 22 and 4,330 / 81.69. It was still 92 of 92 in window, with no late jobs, and it
passed every checker test. The dashboard then reports that CP-SAT returned the baseline's plan in
4 of 5 cases, not 5 of 5. All other rows matched. The recorded plan has 6 routes over the 10 h working day, plus 2 shared-crew breaches
with 2 crews. Solver status per stage: [scheduling_real_month.md](scheduling_real_month.md). No
optimisation advantage or saving is claimed.

### 4.5 Dashboard

```powershell
streamlit run app/app.py
```

Open <http://localhost:8501>. The default data mode is the synthetic demo. The **Fleet & weather** tab
reads `data/shareable/` and, when the scripts above have been run, `reports/`. Expected values:
- 17.8% fleet utilisation and 0.54 drones per working day;
- 67.5% (plan) / 53.6% (tracker) on plan;
- a November table of 11 rows, matching 4.4;
- the note "CP-SAT returned the rule baseline's plan in 5 of the 5 cases where it found one".

### 4.6 Fictional scheduling demos (milestones 4-5)

```powershell
python scripts/run_schedule.py
python scripts/compare_schedulers.py --time-limit 20 --seed 42 --workers 1
```

Results and expected tables: [scheduling_baseline.md](scheduling_baseline.md) and
[scheduling_optimizer.md](scheduling_optimizer.md).

## 5. Data availability

| Data | Location | Availability |
| --- | --- | --- |
| Synthetic demonstration data | `data/sample/demo_operations.csv` | Public, in this repository. Entirely synthetic (hand-written). |
| Fictional scheduling scenarios | `examples/scheduling_demo/`, `examples/scheduling_comparison/` | Public, in this repository. Fictional. |
| Anonymised shareable dataset and November 2026 scenarios | `data/shareable/` | Public, in this repository. Derived from company operational records: codes only, coordinates at 1 decimal place at most, distances rounded to 5 km. Every result in section 4 uses only this data. |
| Private operational sources (integrated dataset package, analysis workbook, weather files) | Outside the repository | **Not public.** Access requires the company's permission. They are needed only to rebuild `data/shareable/` (`scripts/build_shareable_dataset.py`), for the private EDA (`scripts/run_eda.py`) and for the private-mode views. Their results are not published. |

## 6. Fresh-clone check (15 December 2026)

A new clone of `main` at commit 334e9c6, plus this release's changes, in a new folder outside the
working repository. It used a new virtual environment (Python 3.14.7) and
`pip install -r requirements.txt` followed by `pip install -e ".[app,dev,optimizer,ml]"`. pip installed
the pinned versions from its local cache. `pip check`: no broken requirements.

| Step | Result | Matches the published results? |
| --- | --- | --- |
| `python -m pytest` | 321 passed, 0 failed, 0 skipped (1 min 36 s) | yes |
| `run_utilisation.py` (tracker and plan) | 827 flights, 17.8%, 0.54, 53.6% / 67.5% | yes: all 18 output files identical, cell for cell |
| `run_prediction.py` | 4 min 28 s | yes: all 13 result CSVs identical, cell for cell; metadata identical apart from time and version |
| `evaluate_november.py` (published command) | 36 min 20 s; exit 0 | all rows except one: CP-SAT weekly 2 × 2 differed (see 4.4); the whole-month runs gave the same plans as the baseline, as before. Runtimes differ: the 2-drone and 3-crew month runs took 737 s and 702 s against 332 s and 299 s. The 2×3 month stage 3 ended FEASIBLE at the baseline's travel value, where the published run had UNKNOWN. |
