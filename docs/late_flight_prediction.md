# Late-flight prediction

Development stage 7 (December 2026); sensitivity and post-hoc checks added in stage 7b.
- Package: `src/agriflight/prediction/`.
- Script: `scripts/run_prediction.py`.
- Data: `data/shareable/` only.
- Outputs: `reports/prediction/` (git-ignored).

## Problem

Will a planned drone flight be completed **after** its planned date? The prediction must use only
information available on the planned date. A useful model would let a planner add slack to, or move,
flights that are likely to slip.

## Data and target

- **Rows:** records in `plan_vs_actual.csv` that have both a planned and a completed date. Records that
  are not in the plan, or not completed, are excluded. Each plan source is modelled separately:
  - `plan`: the monthly planner tabs and PDF schedules. 476 rows, June-November 2026, 122 late (25.6%).
  - `tracker`: the operations tracker's scheduled date. 526 rows, January-November 2026, 50 late (9.5%).
    The tracker's scheduled date is sometimes updated after a move, which hides delays.
- **Target:** `late` = completed date > planned date.
- **Features** (built in `prediction/features.py`; none uses the completed date):
  - **Planned-date weather** (joined through `farms.csv` → `weather_code`): `precip`, `precipprob`,
    `windspeed`, `humidity`, `cloudcover`. This is the recorded daily weather of that day, used as a
    proxy for what the planner would see that morning. It is **not** a forecast, so the weather signal
    is optimistic.
  - **Previous rain:** `prev3_rain_mm`, the rain over the 3 days before the planned date. It is NaN
    unless all three days are known.
  - **Calendar:** `month`, `weekday`.
  - **Farm:** `area_ha`, `zone_far`, `road_km_one_way`, `travel_h_one_way` (rounded as published),
    `group_size` (number of farms in the farm's proposed group).
  - **Vehicle evidence:** `vehicle_4wd_evidence` and `vehicle_standard_evidence`. These are **constant 0**
    because vehicle suitability is unknown for every farm in the shareable data.
  - **Missing indicators:** `weather_missing`, `prev3_rain_missing`, `location_missing`.
- **Missing values:** missing values stay NaN; they are never filled with 0.
  - Gradient boosting uses NaN natively.
  - Logistic regression imputes the training median inside its pipeline, and the indicators carry the
    fact that a value was missing.

## Split and validation

- **Time split:** the earliest ~70% of rows by planned date are the training set and the rest are the
  test set. All rows of the cut-off date stay in training, so no date is in both.

  | Source | Train (planned dates) | Train late | Test (planned dates) | Test late |
  | --- | --- | --- | --- | --- |
  | plan | 337 rows up to 2026-10-08 (54 dates) | 70 (20.8%) | 139 rows from 2026-10-09 (20 dates) | 52 (37.4%) |
  | tracker | 369 rows up to 2026-08-17 (85 dates) | 28 (7.6%) | 157 rows from 2026-08-20 (27 dates) | 22 (14.0%) |

- **Tuning:** `GridSearchCV` with `TimeSeriesSplit(n_splits=4)` inside the training set, scored by
  average precision (PR-AUC).
- **Decision threshold:** the threshold that maximises F1 on out-of-fold predictions from the same
  training folds. The test set is never used for any choice. A test with flipped test labels confirms
  that hyperparameters, threshold and model choice don't change.
- **Best model:** the learned model with the higher training-CV PR-AUC, not the one with the better
  test result.

## Models and chosen hyperparameters

All models use `random_state=42` and scikit-learn 1.10.0.

| Model | Description | Grid | Chosen (plan) | Chosen (tracker) |
| --- | --- | --- | --- | --- |
| B0 | majority class | - | - | - |
| B1 | existing weather rule: late when rain ≥ 10 mm or wind ≥ 30 km/h on the planned date (`agriflight.utilisation.slippage`, thresholds from `assumptions_example.json`) | - | - | - |
| M1 | logistic regression: median imputation, standard scaling, `class_weight="balanced"` | alpha ∈ {100, 10, 1, 0.1} (= C ∈ {0.01, 0.1, 1, 10}) | alpha 100 (C 0.01) | alpha 0.1 (C 10) |
| M2 | `HistGradientBoostingClassifier` | learning_rate ∈ {0.05, 0.1}, max_depth ∈ {2, 3}, max_iter ∈ {100, 300} | 0.05 / 2 / 300 | 0.05 / 2 / 100 |

Training-CV PR-AUC:
- Plan: M1 0.332, M2 0.351, so M2 was selected.
- Tracker: M1 0.116, M2 0.106, so M1 was selected.

## Results (test set)

Two 95% bootstrap intervals are given for PR-AUC, each from 2,000 paired resamples:
- **Rows:** individual rows are resampled.
- **By date:** whole planned dates are resampled. This is more honest, because flights on the same
  day are not independent.

**plan source** (test late rate 37.4%)

| Model | PR-AUC | 95% CI rows | 95% CI by date | ROC-AUC | F1 late | Recall late | Precision late | Threshold | TN / FP / FN / TP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B0 majority | 0.374 | 0.295-0.453 | 0.165-0.563 | 0.500 | 0.000 | 0.000 | 0.000 | 0.5 | 87 / 0 / 52 / 0 |
| B1 weather rule | 0.408 | 0.316-0.506 | 0.177-0.688 | 0.562 | 0.483 | 0.538 | 0.438 | 0.5 | 51 / 36 / 24 / 28 |
| M1 logistic | 0.690 | 0.558-0.827 | 0.337-0.888 | 0.786 | **0.692** | 0.692 | **0.692** | 0.598 | 71 / 16 / 16 / 36 |
| M2 gradient boosting | **0.785** | 0.672-0.879 | 0.290-0.949 | **0.853** | 0.545 | 1.000 | 0.374 | 0.0003 | 0 / 87 / 0 / 52 |

- **Against B1:** M2, selected on training CV, beats B1 by +0.377 PR-AUC. The 95% interval is
  +0.266 to +0.482 by rows and +0.057 to +0.529 by date.
- **M2's threshold:** its out-of-fold training scores were weak (PR-AUC 0.19), and the F1-best
  threshold is almost zero. At that threshold it labels every test flight late, so its F1 and
  confusion matrix are no better than "always late". M2 ranks flights well (PR-AUC, ROC-AUC), but it
  has no usable decision threshold chosen without the test set.
- **M1** is the better classifier at its training-chosen threshold.

**tracker source** (test late rate 14.0%)

| Model | PR-AUC | 95% CI rows | 95% CI by date | ROC-AUC | F1 late | Recall late | Precision late | Threshold | TN / FP / FN / TP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B0 majority | 0.140 | 0.089-0.197 | 0.047-0.257 | 0.500 | 0.000 | 0.000 | 0.000 | 0.5 | 135 / 0 / 22 / 0 |
| B1 weather rule | 0.128 | 0.082-0.188 | 0.045-0.253 | 0.433 | 0.156 | 0.318 | 0.103 | 0.5 | 74 / 61 / 15 / 7 |
| M1 logistic | 0.186 | 0.073-0.330 | 0.049-0.479 | 0.302 | 0.108 | 0.182 | 0.077 | 0.848 | 87 / 48 / 18 / 4 |
| M2 gradient boosting | 0.114 | 0.075-0.180 | 0.042-0.264 | 0.376 | 0.207 | 0.682 | 0.122 | 0.015 | 27 / 108 / 7 / 15 |

**No model beats the baselines on the tracker source.**
- M1, selected on training CV, scores +0.058 PR-AUC over B1, but the interval includes zero (−0.046 to
  +0.199 by rows; −0.077 to +0.394 by date).
- Every model's ROC-AUC is below 0.5, so the models rank flights worse than chance.
- With only 28 late flights in training, there is no reliable signal.

## Permutation importance

Importance is computed for the best model (by training CV) on the test set: 30 repeats, measured as
the drop in PR-AUC.
- **Plan (M2):**
  - `group_size` dominates (0.179 ± 0.044), then `road_km_one_way` (0.061) and `humidity` (0.033).
    Rain-related features contribute almost nothing, and `prev3_rain_mm` is slightly negative.
  - The largest proposed group (17 farms on an overnight trip) was late 83% of the time in training
    and 85% in test.
  - So the learned skill is mostly "which farm cluster is it", a stable location effect, not weather.
- **Tracker (M1):** small importances spread across distance, zone and weather. This is consistent
  with there being no reliable signal.

## Interpretation

- **Plan source:** the learned models clearly outrank the weather rule and the majority class. This
  holds even with the more cautious date-level interval. Most of the gain comes from farm location and
  group, which says lateness concentrates in the far, overnight-trip cluster. A simple "flag that
  group" rule was not defined before the results were seen. It is now reported as the post-hoc
  baseline B2 under "Sensitivity and post-hoc checks", and it captures much of the gain.
- **Tracker source:** prediction does not work. Delays are rarer and partly hidden by date edits, and
  nothing beats the baselines.
- **Weather:** neither source shows that planned-date weather explains lateness well. The weather
  rule (B1) is only slightly better than the majority class on the plan source and worse on the
  tracker source.

## Sensitivity and post-hoc checks (stage 7b)

Added after the stage-7 results were reviewed. The **primary, pre-registered result remains
late = slip > 0 days** (the tables above). Everything in this section is either a sensitivity
analysis or a post-hoc check. None of it changes the primary result, and none of it was used to
choose models, hyperparameters or thresholds.

### What was run

- **Target sensitivity:** the same evaluation (same features, split, grids, folds, threshold rule,
  seed and bootstrap) with late defined as slip > 0, slip > 2 and slip > 5 days. Here
  slip = completed date − planned date. 5 days is the cadence window in the assumptions, used here only
  as a label threshold. The ±5-day cadence is still not applied to real records as a service rule. The
  split depends only on planned dates, so train and test rows are identical at every threshold; only the
  labels change.
- **Post-hoc baseline B2:** "late if the farm is in an overnight group". Its score is 1 for farms in a
  group with `trip_type = Overnight stay` in `farm_groups.csv` (only G06, 17 farms, 2 drone-days) and 0
  otherwise. It was suggested **after** the stage-7 results were seen, so it is labelled post hoc and
  is **not** a candidate for model selection. Its PR-AUC comes from a binary score (a two-point
  precision-recall curve). `overnight_group` is not a model feature.
- **Paired differences:** M1 − B2 and M2 − B2 use the same 2,000 paired resamples (rows, and whole
  planned dates) as M − B1.
- **Guard:** an evaluation is refused if the training or test set has fewer than 5 late flights. No
  run hit the guard; the smallest was tracker, slip > 5, with 10 late in training and 8 in test.

Reproduce with `python scripts/run_prediction.py` (about 5 minutes; outputs in `reports/prediction/`,
with the sensitivity runs in `{source}_slip_gt{k}_metrics.csv` and the artefact table in
`trip_length_artefact.csv`).

### Metrics for each late definition (test set)

The slip > 0 rows for B0, B1, M1 and M2 are identical to the primary tables above; B2 is new.

**plan, late = slip > 0 days (primary, pre-registered)**: train late 70 of 337 (20.8%), test late 52 of 139 (37.4%). Selected on training CV: M2 (CV PR-AUC M1 0.332, M2 0.351).

| Model | PR-AUC | 95% CI rows | 95% CI by date | ROC-AUC | F1 late | Recall late | Precision late | Threshold | TN / FP / FN / TP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B0 majority | 0.374 | 0.295-0.453 | 0.165-0.563 | 0.500 | 0.000 | 0.000 | 0.000 | 0.500 | 87 / 0 / 52 / 0 |
| B1 weather rule | 0.408 | 0.316-0.506 | 0.177-0.688 | 0.562 | 0.483 | 0.538 | 0.438 | 0.500 | 51 / 36 / 24 / 28 |
| B2 overnight group (post hoc) | 0.641 | 0.523-0.752 | 0.247-0.864 | 0.750 | 0.674 | 0.558 | 0.853 | 0.500 | 82 / 5 / 23 / 29 |
| M1 logistic | 0.690 | 0.558-0.827 | 0.337-0.888 | 0.786 | 0.692 | 0.692 | 0.692 | 0.598 | 71 / 16 / 16 / 36 |
| M2 gradient boosting | 0.785 | 0.672-0.879 | 0.290-0.949 | 0.853 | 0.545 | 1.000 | 0.374 | 2.7e-04 | 0 / 87 / 0 / 52 |

**plan, late = slip > 2 days (sensitivity analysis)**: train late 57 of 337 (16.9%), test late 36 of 139 (25.9%). Selected on training CV: M1 (CV PR-AUC M1 0.465, M2 0.271).

| Model | PR-AUC | 95% CI rows | 95% CI by date | ROC-AUC | F1 late | Recall late | Precision late | Threshold | TN / FP / FN / TP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B0 majority | 0.259 | 0.187-0.331 | 0.064-0.464 | 0.500 | 0.000 | 0.000 | 0.000 | 0.500 | 103 / 0 / 36 / 0 |
| B1 weather rule | 0.299 | 0.209-0.402 | 0.071-0.636 | 0.583 | 0.420 | 0.583 | 0.328 | 0.500 | 60 / 43 / 15 / 21 |
| B2 overnight group (post hoc) | 0.557 | 0.402-0.705 | 0.122-0.924 | 0.785 | 0.686 | 0.667 | 0.706 | 0.500 | 93 / 10 / 12 / 24 |
| M1 logistic | 0.526 | 0.381-0.697 | 0.124-0.855 | 0.782 | 0.635 | 0.750 | 0.551 | 0.612 | 81 / 22 / 9 / 27 |
| M2 gradient boosting | 0.776 | 0.646-0.877 | 0.234-0.977 | 0.879 | 0.411 | 1.000 | 0.259 | 3.2e-04 | 0 / 103 / 0 / 36 |

**plan, late = slip > 5 days (sensitivity analysis)**: train late 53 of 337 (15.7%), test late 22 of 139 (15.8%). Selected on training CV: M1 (CV PR-AUC M1 0.458, M2 0.264).

| Model | PR-AUC | 95% CI rows | 95% CI by date | ROC-AUC | F1 late | Recall late | Precision late | Threshold | TN / FP / FN / TP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B0 majority | 0.158 | 0.101-0.223 | 0.009-0.371 | 0.500 | 0.000 | 0.000 | 0.000 | 0.500 | 117 / 0 / 22 / 0 |
| B1 weather rule | 0.241 | 0.145-0.351 | 0.014-0.600 | 0.686 | 0.395 | 0.773 | 0.266 | 0.500 | 70 / 47 / 5 / 17 |
| B2 overnight group (post hoc) | 0.422 | 0.256-0.590 | 0.020-0.969 | 0.814 | 0.607 | 0.773 | 0.500 | 0.500 | 100 / 17 / 5 / 17 |
| M1 logistic | 0.315 | 0.210-0.463 | 0.024-0.918 | 0.796 | 0.571 | 0.909 | 0.417 | 0.629 | 89 / 28 / 2 / 20 |
| M2 gradient boosting | 0.799 | 0.634-0.922 | 0.023-1.000 | 0.900 | 0.493 | 0.773 | 0.362 | 0.130 | 87 / 30 / 5 / 17 |

**tracker, late = slip > 0 days (primary, pre-registered)**: train late 28 of 369 (7.6%), test late 22 of 157 (14.0%). Selected on training CV: M1 (CV PR-AUC M1 0.116, M2 0.106).

| Model | PR-AUC | 95% CI rows | 95% CI by date | ROC-AUC | F1 late | Recall late | Precision late | Threshold | TN / FP / FN / TP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B0 majority | 0.140 | 0.089-0.197 | 0.047-0.257 | 0.500 | 0.000 | 0.000 | 0.000 | 0.500 | 135 / 0 / 22 / 0 |
| B1 weather rule | 0.128 | 0.082-0.188 | 0.045-0.253 | 0.433 | 0.156 | 0.318 | 0.103 | 0.500 | 74 / 61 / 15 / 7 |
| B2 overnight group (post hoc) | 0.257 | 0.108-0.406 | 0.071-0.545 | 0.568 | 0.240 | 0.136 | 1.000 | 0.500 | 135 / 0 / 19 / 3 |
| M1 logistic | 0.186 | 0.073-0.330 | 0.049-0.479 | 0.302 | 0.108 | 0.182 | 0.077 | 0.848 | 87 / 48 / 18 / 4 |
| M2 gradient boosting | 0.114 | 0.075-0.180 | 0.042-0.264 | 0.376 | 0.207 | 0.682 | 0.122 | 0.015 | 27 / 108 / 7 / 15 |

**tracker, late = slip > 2 days (sensitivity analysis)**: train late 17 of 369 (4.6%), test late 16 of 157 (10.2%). Selected on training CV: M2 (CV PR-AUC M1 0.095, M2 0.117).

| Model | PR-AUC | 95% CI rows | 95% CI by date | ROC-AUC | F1 late | Recall late | Precision late | Threshold | TN / FP / FN / TP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B0 majority | 0.102 | 0.057-0.153 | 0.015-0.211 | 0.500 | 0.000 | 0.000 | 0.000 | 0.500 | 141 / 0 / 16 / 0 |
| B1 weather rule | 0.093 | 0.054-0.147 | 0.018-0.211 | 0.433 | 0.119 | 0.312 | 0.074 | 0.500 | 78 / 63 / 11 / 5 |
| B2 overnight group (post hoc) | 0.270 | 0.076-0.461 | 0.039-1.000 | 0.594 | 0.316 | 0.188 | 1.000 | 0.500 | 141 / 0 / 13 / 3 |
| M1 logistic | 0.108 | 0.044-0.276 | 0.018-0.458 | 0.213 | 0.174 | 0.125 | 0.286 | 0.701 | 136 / 5 / 14 / 2 |
| M2 gradient boosting | 0.083 | 0.047-0.156 | 0.027-0.226 | 0.316 | 0.000 | 0.000 | 0.000 | 0.564 | 139 / 2 / 16 / 0 |

**tracker, late = slip > 5 days (sensitivity analysis)**: train late 10 of 369 (2.7%), test late 8 of 157 (5.1%). Selected on training CV: M2 (CV PR-AUC M1 0.049, M2 0.052).

| Model | PR-AUC | 95% CI rows | 95% CI by date | ROC-AUC | F1 late | Recall late | Precision late | Threshold | TN / FP / FN / TP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B0 majority | 0.051 | 0.019-0.089 | 0.007-0.122 | 0.500 | 0.000 | 0.000 | 0.000 | 0.500 | 149 / 0 / 8 / 0 |
| B1 weather rule | 0.046 | 0.019-0.083 | 0.012-0.116 | 0.338 | 0.026 | 0.125 | 0.015 | 0.500 | 82 / 67 / 7 / 1 |
| B2 overnight group (post hoc) | 0.205 | 0.025-0.525 | 0.007-0.866 | 0.622 | 0.364 | 0.250 | 0.667 | 0.500 | 148 / 1 / 6 / 2 |
| M1 logistic | 0.092 | 0.026-0.291 | 0.016-0.433 | 0.549 | 0.132 | 1.000 | 0.071 | 0.002 | 44 / 105 / 0 / 8 |
| M2 gradient boosting | 0.056 | 0.025-0.127 | 0.023-0.153 | 0.405 | 0.065 | 0.375 | 0.036 | 0.006 | 68 / 81 / 5 / 3 |

### Differences in PR-AUC (95% paired bootstrap intervals)

"Selected" is the learned model chosen on training CV for that run. The B2 rows are post hoc.

| Source | Late definition | Difference | Observed | 95% CI rows | 95% CI by date |
| --- | --- | --- | --- | --- | --- |
| plan | slip > 0 | M2 − B1 | +0.377 | +0.266 to +0.482 | +0.057 to +0.529 |
| plan | slip > 0 | M1 − B2 | +0.049 | -0.020 to +0.133 | -0.096 to +0.291 |
| plan | slip > 0 | M2 − B2 | +0.144 | +0.084 to +0.210 | -0.006 to +0.270 |
| plan | slip > 2 | M1 − B1 | +0.227 | +0.082 to +0.402 | -0.048 to +0.518 |
| plan | slip > 2 | M1 − B2 | -0.031 | -0.104 to +0.074 | -0.228 to +0.201 |
| plan | slip > 2 | M2 − B2 | +0.219 | +0.126 to +0.309 | -0.053 to +0.349 |
| plan | slip > 5 | M1 − B1 | +0.074 | -0.019 to +0.203 | -0.192 to +0.622 |
| plan | slip > 5 | M1 − B2 | -0.107 | -0.178 to -0.010 | -0.288 to +0.193 |
| plan | slip > 5 | M2 − B2 | +0.376 | +0.267 to +0.487 | +0.001 to +0.526 |
| tracker | slip > 0 | M1 − B1 | +0.058 | -0.046 to +0.199 | -0.077 to +0.394 |
| tracker | slip > 0 | M1 − B2 | -0.071 | -0.262 to +0.124 | -0.442 to +0.301 |
| tracker | slip > 0 | M2 − B2 | -0.143 | -0.280 to -0.011 | -0.483 to +0.020 |
| tracker | slip > 2 | M2 − B1 | -0.010 | -0.040 to +0.045 | -0.091 to +0.129 |
| tracker | slip > 2 | M1 − B2 | -0.162 | -0.284 to -0.024 | -0.697 to -0.013 |
| tracker | slip > 2 | M2 − B2 | -0.188 | -0.355 to -0.017 | -0.922 to +0.007 |
| tracker | slip > 5 | M2 − B1 | +0.010 | -0.004 to +0.067 | -0.003 to +0.086 |
| tracker | slip > 5 | M1 − B2 | -0.113 | -0.318 to +0.007 | -0.560 to +0.017 |
| tracker | slip > 5 | M2 − B2 | -0.149 | -0.482 to +0.029 | -0.786 to +0.075 |

**Do M1/M2 beat the post-hoc B2?**
- **Plan, slip > 0 (primary):** M2 is above B2 by +0.144. The row interval excludes zero, but the
  date interval does not (−0.006 to +0.270). M1 is above B2 by +0.049, and both intervals include zero.
  So neither learned model clearly beats "flag the overnight group" once same-day dependence is
  allowed for.
- **Plan, slip > 2:** M2 +0.219 (date interval includes zero); M1 −0.031 (training CV selected M1).
- **Plan, slip > 5:** M2 +0.376, the only date interval that excludes zero, and only just (+0.001).
  M1 −0.107, and training CV selected M1. M2 here ranks well, but it was not the model selected on
  training CV.
- **Tracker (all thresholds):** both learned models are below B2. B2 itself flags only 3 test flights
  (all late at slip > 0), and its intervals are very wide. Nothing on the tracker source is reliable.

### Multi-day trip artefact

A 2-day overnight trip cannot fly all of its farms on one planned date. If every farm carries the
trip's first date, farms flown on day 2 are "late" by 1 day by construction.

- **Definition:** a late flight (slip > 0) counts as within the trip's own length when its farm is in
  a group with `drone_days_needed` > 1 and 1 ≤ slip ≤ `drone_days_needed` − 1. For G06 (2 drone-days)
  that is a slip of exactly 1 day.
- **Upper bound:** this overstates the artefact, because a genuine 1-day delay is counted too.
- **Shares:** the table gives each count as a share of the group's own late flights and as a share of
  all late flights in that source. G06 is the only multi-day group.

| Source | Group | Drone-days | Late flights in group | Late within trip length | Share of group's late | Share of all late |
| --- | --- | --- | --- | --- | --- | --- |
| plan | G06 | 2 | 48 | 4 | 8.3% | 3.3% (4 of 122) |
| tracker | G06 | 2 | 5 | 0 | 0.0% | 0.0% (0 of 50) |

The artefact is small. G06's late plan flights slip by 1 day (4), 2 (1), 3 (7), 6 (2), 7 (9), 8 (7),
9 (11), 10 (1), 13 (4), 14 (1) and 16 days (1). That is 36 of 48 slipped by 6 days or more. G06's
lateness is mostly deferral by about a week or more, not day 2 of the same trip.

### How `farm_groups.csv` was built

This is what the available records show:
- **Source:** `farm_groups.csv` is copied, with codes only, from the `Farm_Groups` sheet of the
  utilisation workbook (v7) by `scripts/build_shareable_dataset.py`. The builder does not form groups.
- **Method note in the workbook:** groups were "built with a route-saving method (Clarke–Wright) under
  the field-day length and 500 ha limits", with far farms compared as day trip vs overnight stay. The
  Assumptions sheet says groups are built in Python with default inputs, and that changing inputs
  "updates distances/hours but not group membership".
- **Locations:** the Assumptions sheet says farm positions come from the weather files, and "the few
  farms without a file use positions estimated from farms flown on the same day".
- **No grouping code survives:** the script that applied the December 2026 update (v6 → v7) only
  rewrote route order and distance on 7 existing group rows and adjusted dates and notes on the draft
  schedule. It did not form or change groups. Group due dates on the draft schedule come from October
  flights, but that sheet is not used here.
- **Co-flight agreement:** farm pairs flown together on the same day by the same drone share a proposed
  group 61% of the time in November, against 7% for random pairs of grouped farms. September is
  similar (62%), October 53%, and January-August 33-47%. Nearby farms are flown together in every
  month, so geography alone explains much of the agreement. But the higher September-November agreement
  is consistent with groups that reflect recent co-flights.

**Conclusion:** the records do **not** show that grouping used completion data or the late/on-time
outcome. They also cannot rule out that flight dates entered the grouping:
- indirectly, through positions estimated from same-day flights for farms that had no weather file at
  the time;
- or through calibration against recent (including November) routes.

This is now listed as a limitation below.

### Interpretation

- **Summary:** in these records, delays are associated mainly with trip structure and location, not
  with planned-date rain.
- **Plan source:** at every threshold, the strongest single predictor is the overnight group or group
  size, then distance. Planned-date rain and wind add almost nothing. The weather rule (B1) is
  near the majority baseline at slip > 0 and slip > 2, and the learned models' advantage over B1
  shrinks as the threshold rises. The post-hoc one-line rule B2 is level with or above M1 and is not clearly beaten by
  M2 on the cautious date-level interval. Most of what the models learn is "is this the far, overnight
  cluster".
- **Mechanism:** the multi-day trip artefact explains at most 3.3% of plan-source late flights.
  The overnight cluster's lateness is mostly week-scale deferral. The data do not say why: crew
  availability, trip planning, or weather on days other than the planned date are all possible and
  untested.
- **Tracker source:** nothing is reliable, so it neither supports nor contradicts this reading.
- **Caveats:** this is an association in one company's 2026 records, on 20 test dates. Weather is
  observed, not forecast. B2 is post hoc, and `group_size` and `overnight_group` may carry information
  from the period they were built in (see below). It is not evidence that weather never matters, and it
  is not a dispatch rule.

## Limitations

- **Small sample:** the test sets have 139 and 157 rows on only 20 and 27 planned dates. The intervals
  are wide, especially by date.
- **Distribution shift:** the plan source changes from planner tabs (June-August, 0-20% late) to PDF
  schedules (September-November, 25-57% late). The test period is October-November only. `month`
  values seen in test (November) were never seen in training.
- **Optimistic weather:** observed weather is used in place of a forecast.
- **Group features may not be known in advance:** `group_size` (and B2's `overnight_group`) come from
  proposed groups in the v7 workbook. They are treated as location attributes. The records do not show
  that grouping used completion data or outcomes. But they cannot rule out that actual flight dates,
  including November co-flights, influenced group membership:
  - through positions estimated from same-day flights for farms that had no weather file;
  - or through calibration against recent routes. Same-day co-flight agreement with the groups is 61%
    in November, against 33-47% in January-August.

  The plan-source test period (9 October onwards) includes November. So the group features, and the
  gain they give, may be optimistic. See "How `farm_groups.csv` was built".
- **Post-hoc checks:** B2 and the slip > 2 / slip > 5 runs were added after the primary results were
  seen. They are reported for context, not as confirmatory results.
- **Constant feature:** vehicle suitability is unknown for every farm.
- **Tracker dates:** tracker dates can be rewritten after a move, so tracker-source lateness is
  understated.
- **No dispatch claim:** these results describe one company's 2026 records. They are not a validated
  dispatch tool and make no claim about other periods or companies.
