# Technical checkpoint notes (checkpoint date: 30 November 2026)

Current version: **v1.0.0** (release, 15 December 2026), covering milestones 1-5 and development stages 6-9.
Final submission: 23 December 2026.

| Milestone | Version | Scope |
| --- | --- | --- |
| 1 | v0.1.0 | Foundation: Data Readiness Dashboard on synthetic demonstration data |
| 2 | v0.2.0 | Read-only integration of the private operational dataset |
| 3 | v0.3.0 | EDA, coverage-target feasibility and guarded (unfitted) baseline |
| 4 | v0.4.0 | Rule-based scheduling baseline on fictional scenarios |
| 5 | v0.5.0 | CP-SAT optimizer and baseline comparison on fictional scenarios |
| Stages 6-9 | v1.0.0 | Anonymised shareable dataset, utilisation, late-flight prediction, November 2026 scheduler evaluation, Fleet & weather tab, pinned requirements and reproducibility guide |

As of v1.0.0, late-flight classifiers have been trained and evaluated on the anonymised shareable dataset
only (stage 7); coverage-model training is still blocked (see milestone 3). Both schedulers have been run
on fictional scenarios and on the anonymised November 2026 scenario (stage 8); no optimisation advantage
or saving is claimed. Results from the private records stay in a private folder outside this repository.
Each milestone's section below records its results as they were at the time.

## Milestone 1 - Foundation (v0.1.0, recorded 24 November 2026)

At this milestone there was no trained model, no scheduler, and no analysis of
real company records in this repository.

### Implemented

- Demonstration data contract (`docs/data_contract.md`, `src/agriflight/data/schema.py`).
- Hand-written synthetic dataset, 27 rows, 6 fictional units, 3 fictional
  clients, with 7 documented intentional quality issues
  (`data/sample/demo_operations.csv`, `data/sample/README.md`).
- Loader: text-preserving CSV reading, `source_row` provenance, clear errors
  for empty, missing, non-UTF-8 and malformed files.
- Validator: structured issue table covering missing columns, missing
  required values, duplicate IDs, invalid dates, record-type-conditional
  dates, invalid/negative areas, unexpected record types and non-synthetic origin.
- Summary service: rows per record type (never merged), distinct units and
  clients, valid date ranges per record type, blank-value summary.
- Streamlit dashboard with Overview, Data Explorer (filters, in-memory CSV
  upload), Data Quality and Project Status views.
- Installable package (`pip install -e ".[app,dev]"`), `.gitignore` privacy
  rules, Streamlit configured for localhost-only, headless use with usage
  statistics disabled.

### Test outcomes (actual)

Environment: Windows 11, Python 3.14.7, pandas 3.1.1, Streamlit 1.67.0,
pytest 9.2.0.

| Check | Result |
| --- | --- |
| `python -m pytest` (loader 16, validation 21, summary 6, app smoke 2) | **45 passed**, 0 failed |
| Bundled demo validation | Exactly the 7 documented issues detected, all severity `error` |
| Headless app test (`streamlit.testing.AppTest`) | Script runs without exception; demo notice, "Validation failed: 7 error(s)", four tabs and the 27-row metric are rendered; upload mode with no file renders without error |
| Server startup (`streamlit run app/app.py`) | Server started; `/_stcore/health` returned `ok` on 127.0.0.1; not reachable on the LAN address |
| Fresh clone following README commands | Install succeeded, 45 passed, server started; working tree stayed clean. A first attempt in a very long folder path failed during `pip install` (Windows path-length limit, Streamlit package files) - see README Windows note |

### Not yet verified

- Manual interaction in a real browser (clicking tabs, filters, uploading a
  file, visual layout). Only headless script execution and server startup
  were checked automatically.
- Behaviour on Python versions other than 3.14.7, and on macOS/Linux.

### Current limitations

- Only the demonstration schema is supported; raw company workbooks cannot be
  loaded (a reviewed adapter is planned).
- `source_row` assumes no line breaks inside quoted CSV values.
- No completed-service, cadence, overdue or cancellation logic exists by
  design; the business rules are not confirmed.

## Unresolved decisions

- Service periods/episodes to which the 30-day +/-5-day target applies
  (the proposal stated approximately +/-3 days; current guidance is +/-5).
- Cadence anchor date.
- How multi-day captures count as one completed service.
- Source precedence where trackers overlap.
- Approval of operating-unit, farm/division and alias mappings.
- Client onboarding/service start dates.

## Milestone 2 - read-only operational dataset integration (25 November 2026; commit approved by the student 25 November 2026)

Implemented (uncommitted at the time of writing):
- Explicit data modes: synthetic (default) and private, with the private package located through
  `AGRIFLIGHT_DATA_DIR`. There is no fallback to synthetic data.
- Read-only loading of 18 package tables, with strict date/boolean/number parsing and recognition of
  header-only templates.
- Application checks run on load: required columns, primary keys, foreign keys, hierarchy, allowed
  values, and snapshot/manifest reconciliation. These are displayed separately from the package's
  supplied findings.
- Four descriptive views: divisions and readiness; source observations by layer; budget and vehicle
  evidence (with counting safeguards); data quality and readiness.

Actual test outcomes (Windows 11, Python 3.14.7, pandas 3.1.1, Streamlit 1.67.0):

| Check | Result |
| --- | --- |
| Test suite before changes | 45 passed |
| Test suite after changes | 94 passed, 0 failed (one test assertion was corrected during development; see AI log) |
| Headless app run against the real private package (not a committed test) | All five private-mode tabs rendered without exception; the layer, date-field, farm and single-division selectors ran without exception; switching back to synthetic mode cleared the private cache |
| Server startup with `AGRIFLIGHT_DATA_DIR` set | `/_stcore/health` returned `ok` on 127.0.0.1; not reachable on the LAN address |
| Private package integrity after the runs | All FILE_MANIFEST.json hashes still match; no files added |

Manual browser verification: reported as completed by the student on 25 November 2026 (not observed by
the AI assistant). Student review of the design decisions and approval to commit are still pending.

## Milestone 3 - EDA, coverage-target feasibility and guarded baseline (25 November 2026; commit approved by the student 27 November 2026)

Methods are described in [eda_methodology.md](eda_methodology.md). Real-data results are private and are not
reproduced here.

| Kind | Status |
| --- | --- |
| Implemented | EDA (completeness, recorded-date history, gaps between recorded capture dates, area evidence, overlap summary); coverage-target feasibility report; feature-availability review; historical-mean baseline; `scripts/run_eda.py`; app tab *EDA & coverage readiness*. |
| Executed on real records | The EDA and feasibility report, via the script (outputs in the private sibling folder) and a headless app run. |
| Tested only with fictional fixtures | All EDA edge cases, eligibility rules and baseline behaviour, including MAE/RMSE arithmetic. |
| Blocked | Coverage-model training: no verified daily-hectare targets in the inspected integrated package. |
| Baseline on real data | Implemented and tested with fictional fixtures; not fitted or evaluated on operational targets. No real predictive-performance results are available. |
| Feature-availability review | AI-proposed and provisional; not validated. |

Actual automated results (Windows 11, Python 3.14.7): tests before the milestone **94 passed**; after it,
**131 passed**. Two defects were found and fixed during development: a dtype error in the finiteness check,
and a test that mixed exclusion reasons across sources. A packaging issue was also caught: the repository's
`models/` ignore rule would have hidden the new package, so it was renamed to `baselines/`. Headless app run
on real data: the new tab and all layer selections rendered without exception. Server startup: health `ok`.
Browser verification of the new tab has not been performed by the student or recorded.

The Data Science component is **not** complete. Coverage prediction, its evaluation and the scheduling
comparison remain outstanding.

## Milestone 4 - rule-based scheduling baseline (27 November 2026; commit approved by the student 27 November 2026)

Details: [scheduling_baseline.md](scheduling_baseline.md).

| Kind | Status |
| --- | --- |
| Implemented | Scenario input contracts and validator; deterministic greedy day/bundle rule; cost estimation; independent checker; `scripts/run_schedule.py`; synthetic-mode tab *Scheduling baseline*; fictional demo scenario and its generator. |
| Executed on real records | Nothing. No approved real planning scenario exists, and the private dataset was not used. |
| Tested with fictional scenarios | All rule, constraint, cost and checker behaviour. |
| Not claimed | Optimisation, operational validation, ML accuracy, savings, dispatch readiness. No company division is made scheduler-ready. |

Actual automated results (Windows 11, Python 3.14.7): tests before the milestone **131 passed**; after it,
**171 passed**, and **181 passed** after a focused review that added distinct date-window columns and
boundary tests. One test expectation contained an arithmetic error (an expected cost total) and was
corrected; the code's value was right. Fictional demo: 7 of 11 jobs scheduled, 4 not scheduled with
structured reasons, all independent checks passed. Cost coverage is incomplete by design: one rate is
unknown. Browser verification of the new tab has not been performed or recorded.

## Milestone 5 - CP-SAT optimizer and baseline comparison (27 November 2026; commit approved by the student 27 November 2026)

Details: [scheduling_optimizer.md](scheduling_optimizer.md).

| Kind | Status |
| --- | --- |
| Implemented | CP-SAT model (circuit routes per team-day, timing and break semantics shared with the baseline, whole-day resource exclusivity); three-stage lexicographic objective; exact rebuild plus independent check of every itinerary; comparison module and script; comparison section in the scheduling tab; six new fictional scenarios. |
| Executed on real records | Nothing. |
| Tested with fictional scenarios | Optimizer correctness (including a hand-solved case), statuses and fallback, and comparison metrics. |
| Environment change | Added `ortools 9.15.6755`, `absl-py 2.5.1` and `immutabledict 4.3.1`. protobuf went from 7.36.2 to 6.33.6, as OR-Tools requires; `pip check` is clean. |

Actual automated results (Windows 11, Python 3.14.7): tests before the milestone **181 passed**; after it,
**207 passed**, then **216 passed, 0 failed, 0 skipped** after the focused review added rounding and
equivalence checks. With OR-Tools simulated as absent (before the review): 181 passed and 2 optimizer
test modules were skipped. Rounding audit: 0 of 280 durations changed in the seven scenarios. The
baseline's solution is feasible in the optimizer's integer model in all seven.
Every optimizer stage was OPTIMAL in all seven fictional scenarios. All itineraries passed the checker.
Two test doubles were corrected during development; production code was unaffected. Manual browser check
of private mode and the comparison section: reported as completed by the student on 27 November 2026 (not
observed by the AI assistant). Commit approved by the student on 27 November 2026.

## Development stage 6 - utilisation, weather flyability and plan-vs-actual (14 December 2026; in progress)

Details: [utilisation_analysis.md](utilisation_analysis.md). Version label unchanged (v0.5.0) until the
stage is approved.

| Kind | Status |
| --- | --- |
| Implemented | `agriflight.utilisation` (weather loading and flyable-day rules, fleet utilisation, slip status and weather-reason rule); `scripts/run_utilisation.py`; example assumptions file. |
| Executed on real records | Yes, via the script, outputs in the private sibling folder only. Results reconcile exactly with the private analysis workbook of 1 December 2026. |
| Tested with fictional fixtures | All rules, boundaries, missing-weather handling and the output-folder guard. |
| Not claimed | Causal attribution of delays to weather; a trained model; dispatch readiness. |

Automated results (Linux VM, Python 3.10, without Streamlit and OR-Tools installed): **211 passed, 4
skipped** (the skipped modules need Streamlit or OR-Tools). Windows 11 project environment (Python 3.14.7,
pandas 3.1.1, Streamlit and OR-Tools installed), 14 December 2026: **253 passed, 0 failed, 0 skipped**
(216 existing plus 37 new utilisation tests), with 6 pandas deprecation warnings
(`Series.dt.dayofweek`) from the new package.

## Development stage 6 (continued) - anonymised shareable dataset (14 December 2026; in progress)

The student decided to publish an anonymised derivative of the operational data. Details are in
[data/shareable/README.md](../data/shareable/README.md).

| Kind | Status |
| --- | --- |
| Implemented | `agriflight.shareable` (coding, rounding, distance and redaction rules); `scripts/build_shareable_dataset.py`; seven coded CSV files; `--shareable-dir` mode in `scripts/run_utilisation.py`. |
| Executed on real records | Builder run on the private workbook and weather files. The real-name key stays in the private sibling folder. |
| Reproduction | From `data/shareable/` alone, the utilisation, flyable-day and status/reason results are identical to the private run. The daily flyable share differs because 7 unused weather files are excluded; the fleet-flyable day classification is identical. |
| Privacy | Name scan over every published and changed file: 0 real-name hits. Coordinates have at most 1 decimal place. Positive control passed. |
| Not done | Vehicle suitability: it needs the restricted identity key, so every farm is `unknown`. |

Automated results (Windows 11, Python 3.14.7): **281 passed, 0 failed, 0 skipped** (253 before, plus 28
new builder tests), with 9 pandas `dayofweek` deprecation warnings.

## Development stage 7 - late-flight prediction (14 December 2026; in progress)

Details: [late_flight_prediction.md](late_flight_prediction.md).

| Kind | Status |
| --- | --- |
| Implemented | `agriflight.prediction` (a leakage-free modelling table; time-ordered split; B0 majority, B1 weather rule, M1 logistic regression, M2 histogram gradient boosting; TimeSeriesSplit tuning; threshold from training folds; row-level and date-level bootstrap; permutation importance); `scripts/run_prediction.py`. |
| Trained and evaluated on | `data/shareable/`, plan and tracker sources separately. Outputs go to `reports/prediction/` (git-ignored). |
| Result: plan source | M2 PR-AUC 0.785 and M1 0.690, against B1 0.408 and B0 0.374. The advantage over B1 holds under the date-level bootstrap (+0.057 to +0.529). It mostly comes from one far, overnight-trip farm group, not from weather. M2's training-chosen threshold flags every flight late; M1 gives F1 0.692. |
| Result: tracker source | No model beats the baselines: every ROC-AUC is below 0.5 and the PR-AUC intervals overlap B0 and B1. |
| Not claimed | Causal effect of weather; forecast-based prediction (observed weather is used as a proxy); dispatch readiness. |

Automated results (Windows 11, Python 3.14.7, scikit-learn 1.10.0): **293 passed, 0 failed, 0 skipped**
(281 before, plus 12 prediction tests). There are no deprecation warnings: `dt.dayofweek` was replaced
by `dt.day_of_week`, and logistic regression `C` by `alpha`.

### Stage 7b - target sensitivity and post-hoc checks (15 December 2026; commit approved by the student on 15 December 2026)

| Kind | Status |
| --- | --- |
| Sensitivity (late = slip > 2, slip > 5) | Same split and method. Plan source: the selected model's advantage over B1 shrinks from +0.377 (slip > 0) to +0.227 and +0.074, and `group_size` stays the top feature. Tracker: still no reliable signal. slip > 0 remains the primary result. |
| Post-hoc baseline B2 (overnight group) | Plan, slip > 0: B2 PR-AUC 0.641. M2 − B2 = +0.144 (date interval −0.006 to +0.270), M1 − B2 = +0.049 (includes zero). Not used for selection. |
| Multi-day trip artefact | At most 4 of 122 plan late flights (3.3%), 0 of 50 tracker. G06's lateness is mostly deferral of 6 days or more. |
| Group provenance | Clarke–Wright grouping per the workbook note. No completion data shown to be used, but November co-flights or estimated positions cannot be ruled out; this is listed as a limitation. |

Automated results (Windows 11, Python 3.14.7, scikit-learn 1.10.0): **298 passed, 0 failed, 0 skipped**
(293 before, plus 5 tests).

## Development stage 8, part A - schedulers on the anonymised November 2026 scenario (15 December 2026; commit approved by the student on 15 December 2026)

Details: [scheduling_real_month.md](scheduling_real_month.md).

| Kind | Status |
| --- | --- |
| Implemented | `scheduling.month_scenario` (builds a scenario in the existing format from `data/shareable/`; all assumptions in `scenario.json`); `scheduling.month_eval` (scores the recorded month with the same checker, costs and metrics; lists every breach); `scripts/build_november_scenario.py`, `scripts/evaluate_november.py`; optional CP-SAT warm start from the baseline (off by default). |
| Scenario | 92 farms flown in November 2026; planned date ± 5 d (soft); 2 crews × 3 drones; Mon-Fri, 10 h day; 70 ha/h + 0.25 h setup; published travel only (missing = no route). Written to `data/shareable/scenarios/nov2026/` and `nov2026_2drones/`. |
| Result | All plans fly 92 of 92 farms. Inside the window: manual 91, baseline and CP-SAT 75 (the baseline flies early). Drone-days: manual 26, models 21. Road km: models 3,615; manual unknown (20 cross-group legs missing; 3,985 km over its known legs). Cost unknown (no rates). |
| Manual breaches listed | 20 missing legs; 3 drones flying on 17 November against the assumed 2 crews; one G06 route 146 min over the 10 h day. |
| CP-SAT | Warm start: stage 1 OPTIMAL (92), stages 2-3 FEASIBLE with no improvement over the baseline's dates. Cold start: 7 jobs. No optimisation advantage is claimed. |
| 2-drone variant | 0 jobs become unschedulable; crews, not drones, bind under the 2-crew assumption. This is not evidence that a drone can be dropped. |

Automated results (Windows 11, Python 3.14.7): **306 passed, 0 failed, 0 skipped** (298 before, plus 8
tests).

## Development stage 8a - fair November comparison (15 December 2026; commit approved by the student on 15 December 2026)

Details: [scheduling_real_month.md](scheduling_real_month.md). Supersedes the part A results above.

| Kind | Status |
| --- | --- |
| Window | Start hard (planned date − 5 d is `hard_earliest_date`), end soft (lateness penalised and reported), for the baseline, CP-SAT and the scoring of the manual plan. Manual flights before the hard start: 0. |
| Travel | Full BASE/farm matrix in `data/shareable/travel_matrix.csv` (4,278 pairs; haversine × 1.22, 53 km/h; km rounded to 5, hours from the rounded km). Student decision: rounding is the mitigation for approximate position reconstruction. Every plan's travel is now known. Stage 6 and 7 outputs are byte-identical after the rebuild. |
| CP-SAT | New weekly rolling horizon (`scheduling.rolling`, 60 s per week) and a presolve switch (off for this evaluation; with presolve on, no CP-SAT schedule was returned). |
| Result (2 crews × 3 drones) | Manual 91 of 92 in window (1 farm 9 days late), 26 drone-days, 4,145 km / 78.2 h, 6 routes over 10 h, 2 shared crews. Baseline, CP-SAT month and CP-SAT weekly: 92 of 92 in window, 22 drone-days, 4,330 km / 81.7 h, no breaches. Cost unknown. |
| CP-SAT outcome | Every CP-SAT plan returned is identical to the baseline (same day, crew-drone pair and stop order). Stages 1-2 proved optimal; stage 3 (travel) not improved and not proven. 3 crews: the whole-month model (1.2 M arcs) found no solution; the weekly solve did. No optimisation advantage is claimed. |
| Variants | 2 drones: no job lost. 3 crews (sensitivity): baseline and weekly 24 drone-days, 4,590 km. |

Automated results (Windows 11, Python 3.14.7): see the AI assistance log, Session 14.

## Development stage 8, part B and 8b - "Fleet & weather" dashboard tab (15 December 2026; commit approved by the student on 15 December 2026)

| Kind | Status |
| --- | --- |
| Implemented | `agriflight.services.fleet_weather` (monthly utilisation and flyable working days, plan-vs-actual status and likely reasons for both plan sources, the prediction results, and the stage-8a November comparison parsed into one row per fleet and plan); `app/fleet_weather_view.py` (presentation only); a new tab in the default dashboard. `scripts/run_utilisation.py` now imports the shared shareable-data reader. |
| November section | Recorded plan, rule baseline, CP-SAT month and CP-SAT weekly for 2×3, 2×2 and 3×3: jobs before window start, in window, late jobs and days, drone-days, road km, travel hours, breaches. Statements generated from the result files: CP-SAT returned the baseline's plan (5 of 5, checked on the itineraries); travel is not like-for-like (6 recorded routes over 10 h). No advantage or saving claimed. |
| Data shown | `data/shareable/` (labelled as anonymised company data, not synthetic). Result tables are read from `reports/` when the scripts have been run; otherwise the tab says so and gives the command. |
| Status text | `project_status`: "Development stage 8 complete"; ±5-day window for anonymised records with the start HARD and the end soft; no optimisation advantage or saving claimed. |
| Checked | Headless app run with the agent API on the real shareable data: 17.8% utilisation, 0.54 drones per working day, 67.5% / 53.6% on plan, November table of 11 rows, no exception, plan-source switch worked, no console warnings. The student stated a manual browser check was done on 15 December 2026, covering all six tabs (Overview, Data Explorer, Data Quality, Scheduling baseline, Fleet & weather, Project Status) with the expected headline values, as recorded in the student's check document (kept outside the repository). |

Automated results (Windows 11, Python 3.14.7, Streamlit 1.67.0): **319 passed, 0 failed, 0 skipped** (311 before, plus 8
tests).

## Development stage 9 - reproducibility and release v1.0.0 (15 December 2026; commit and tag approved by the student on 16 December 2026)

| Kind | Status |
| --- | --- |
| Implemented | Pinned `requirements.txt` (`pip freeze` of the development environment, editable package excluded; `pip check` clean); [reproducibility.md](reproducibility.md) (environment, hardware, seeds, solver settings, commands, run times, expected headline numbers, data availability); version 1.0.0 in `pyproject.toml`, `agriflight.__version__` and `project_status`; README rewritten; `tests/test_release.py` (version consistency, exact pins). |
| Fresh-clone check | New clone in a new folder, new venv, pinned install: 321 passed; utilisation and prediction outputs identical cell for cell. `evaluate_november` (36 min 20 s) reproduced every row except CP-SAT weekly 2×2: there, a time-limited week-1 solve found a different valid plan (23 drone-days, 4,520 km against 22, 4,330), so CP-SAT matched the baseline in 4 of 5 cases in that run. Details: [reproducibility.md](reproducibility.md), section 6; one-line rerun note added to [scheduling_real_month.md](scheduling_real_month.md). |
| Tests (working repository) | 321 passed, 0 failed, 0 skipped. |

## Next implementation milestone (planned)

1. Local-only adapter from the private staging tables to a reviewed schema,
   with tests using synthetic fixtures only.
2. Configuration files for the approved rules once confirmed.
3. Deduplicated completed-service event ledger.
4. Cadence-window evaluation and a simple daily-coverage baseline,
   followed by the ML comparison described in the proposal.
