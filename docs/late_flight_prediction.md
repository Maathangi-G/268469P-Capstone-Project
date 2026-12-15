# Late-flight prediction

Development stage 7 (December 2026).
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
  group" rule would probably capture much of it. That rule was not tested, because it was not defined
  before the results were seen.
- **Tracker source:** prediction does not work. Delays are rarer and partly hidden by date edits, and
  nothing beats the baselines.
- **Weather:** neither source shows that planned-date weather explains lateness well. The weather
  rule (B1) is only slightly better than the majority class on the plan source and worse on the
  tracker source.

## Limitations

- **Small sample:** the test sets have 139 and 157 rows on only 20 and 27 planned dates. The intervals
  are wide, especially by date.
- **Distribution shift:** the plan source changes from planner tabs (June-August, 0-20% late) to PDF
  schedules (September-November, 25-57% late). The test period is October-November only. `month`
  values seen in test (November) were never seen in training.
- **Optimistic weather:** observed weather is used in place of a forecast.
- **Group size isn't known in advance:** the proposed groups were drawn up in December 2026 from farm
  locations, so `group_size` acts as a location attribute that existed before the planned date.
- **Constant feature:** vehicle suitability is unknown for every farm.
- **Tracker dates:** tracker dates can be rewritten after a move, so tracker-source lateness is
  understated.
- **No dispatch claim:** these results describe one company's 2026 records. They are not a validated
  dispatch tool and make no claim about other periods or companies.
