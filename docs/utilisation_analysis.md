# Drone utilisation, weather flyability and plan-vs-actual analysis

Development stage 6 (post-checkpoint, December 2026). Package: `src/agriflight/utilisation/`.
Script: `scripts/run_utilisation.py`. Assumptions: `examples/utilisation/assumptions_example.json`.

## Question

Is the three-drone fleet over-resourced for the current workload, how many working days does
weather actually allow, and how much of the difference between planned and actual flight dates
can weather plausibly explain?

## Inputs (private, never committed)

| Input | Grain | Used for |
| --- | --- | --- |
| Flight log (sheet `Flight_Log` of the private analysis workbook) | one unit flown by one drone on one date | utilisation |
| Plan/schedule records (`Sched_vs_Complete` = tracker dates; `Plan_vs_Actual` = monthly planner/PDF dates) | one unit with a planned and a completed date | slippage |
| Daily weather CSVs (Visual Crossing layout, one file per farm division, 2026) | unit x day | flyability, slip reasons |

The workbook was assembled with AI assistance in chat on 1 December 2026 from the Site Visit
Planner tracker, the image-processing log, the monthly drone schedules and the weather files. The
script reads only its value columns, never its formulas.

## Method

All thresholds and capacities are explicit inputs in the assumptions file; none is hard-coded.

* **Utilisation**: drone-day used = (drone, date) with at least one flight; working days =
  Monday-Friday (public holidays not modelled); fleet capacity = working days x drones x declared
  capacity per drone-day; utilisation = hectares / capacity; drones needed per working day =
  hectares / (working days x capacity). Period totals recompute ratios; they never average months.
* **Flyable farm-day**: rain < max rain and wind < max wind. Missing rain or wind = unknown.
* **Flyable fleet day**: share of farms with known weather that are flyable >= minimum share;
  a day with no weather is unknown and is reported separately, never as flyable or not flyable.
* **Slip status**: completed - planned date (On plan / Done earlier / Done later / Not in plan /
  Not completed).
* **Likely reason**: a transparent rule on weather at the planned date (heavy rain or high wind ->
  weather; light rain -> possibly weather; dry -> operational). It is an explanation aid, not a
  causal claim and not a trained model.

Deliberate differences from the workbook formulas: a late or early flight with no planned-date rain
value is reported as "weather data not available" instead of being treated as 0 mm / operational.

## Verification

* 37 tests with fictional fixtures (`tests/test_utilisation_*.py`): thresholds at their boundaries,
  missing-is-unknown, duplicate and invalid weather rows, Saturday flights, period-ratio
  recomputation, output-folder guard.
* Reconciliation on real records (run 14 December 2026; outputs in
  `..\Analysis_Private\utilisation_v0_1`, not in the repository): every monthly utilisation figure for
  January-November 2026 and every June-November plan-vs-actual status and reason count equals the
  workbook's own values. No real figures are reproduced here.

## Limitations

* Capacity per drone-day is a company estimate, not a measured maximum; utilisation is relative to it.
* Weather is daily, not hourly, and comes from a gridded provider rather than an on-farm station.
* Public holidays, pilot leave and vehicle availability are not modelled.
* The reason rule cannot distinguish weather at the farm from weather on the route, and cannot see
  client-side reasons (access, harvesting, requests to move).
