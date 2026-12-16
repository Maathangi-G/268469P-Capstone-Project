# Scheduler evaluation on a real month (November 2026, anonymised)

Development stage 8, part A (December 2026), revised in stage 8a (15 December 2026) to make the
comparison fair: hard window start, full travel matrix, weekly CP-SAT and a 3-crew sensitivity row.
- Code: `src/agriflight/scheduling/month_scenario.py` (scenario builder),
  `src/agriflight/scheduling/month_eval.py` (manual-plan scoring and comparison) and
  `src/agriflight/scheduling/rolling.py` (week-by-week CP-SAT).
- Scripts: `scripts/build_november_scenario.py` and `scripts/evaluate_november.py`.
- Inputs: `data/shareable/` only, plus the assumptions in
  `examples/scheduling_real_month/nov2026_assumptions.json`.
- Scenarios: `data/shareable/scenarios/nov2026/` (2 crews × 3 drones), `nov2026_2drones/` and
  `nov2026_3teams/` (3 crews × 3 drones, sensitivity).
- Outputs: `reports/scheduling_nov2026/` (git-ignored).

The results are draft planning comparisons. They are not dispatch authorisation and not a claim of
savings.

## Question

Given the farms that were actually flown in November 2026, how do these three plans compare on the same
model and the same scoring?
- **MANUAL:** the recorded flights.
- **Rule baseline:** the existing rule-based scheduler.
- **CP-SAT:** the existing optimizer.

Further questions: could the same work be scheduled with one drone fewer, and what changes with a third
crew?

## Scenario (all assumptions are in `scenario.json`)

| Item | Value | Source |
| --- | --- | --- |
| Jobs | the 92 farms flown in November 2026 (`flights.csv`), one job per farm | data |
| Due date | the farm's planned date in `plan_vs_actual.csv` (`plan` source; the row completed on the November flight date). All 92 farms have one. | data |
| Window | due date ± 5 days (approved planning assumption for the anonymised records). **Start hard:** no plan may fly a farm before due date − 5 days (`hard_earliest_date`). **End soft:** lateness is penalised and reported, never used to exclude a job. Windows are not clipped to November. | student decision, 15 Dec 2026 |
| Horizon | 1-30 November 2026; Mon-Fri working days (21 days) | student assumption |
| Field day | 10 h, 07:00-17:00, travel included; no separate break | student assumption |
| Fleet | 2 crews (each with one vehicle) × 3 drones = 6 crew-drone bundles. Each crew, vehicle and drone is reserved for the whole day, so at most 2 bundles operate per day, on different drones. Variants: 2 × 2, and 3 × 3 as a sensitivity row. | student assumption |
| Flying time | area ÷ 70 ha/h + 0.25 h setup per farm | student assumption |
| Travel | the full `travel_matrix.csv`: every BASE-farm and farm-farm pair (haversine × 1.22, rounded to 5 km; hours = rounded km ÷ 53 km/h). Each pair is used in both directions. | data + assumption (symmetry) |
| Costs | the shareable data has no cost rates, so every rate is blank: cost is **unknown**, not zero | data |
| Not modelled | overnight stays, public holidays, weather, pilot leave and crew availability, batteries and fuel range, image processing and client deadlines | - |

## Plans and scoring

All plans are scored by the same independent checker (`checker.py`), the same cost functions
(`costs.py`) and the same metrics (`month_eval.plan_metrics`).

- **MANUAL (recorded):** each recorded (flight date, drone) becomes one route. The records lack three
  things, so they are reconstructed, and stated as such:
  - **Stop order:** not recorded. It is rebuilt by nearest neighbour from the base. This probably
    flatters the manual plan.
  - **Crews:** not recorded as teams. Each day's routes get crews in drone order; a day with more
    routes than crews reuses a crew, and the checker reports it.
  - **Unrecorded drones:** flights whose drone is `not_recorded` get a drone not otherwise used that
    day.

  Manual routes are timed without the 10 h limit, so overruns are reported, not dropped. Manual
  flights before a farm's hard window start are kept and listed as breaches. With the full travel
  matrix every manual leg now has a known distance and time.
- **Rule baseline:** unchanged (`rule_baseline.py`).
- **CP-SAT:** unchanged model and objective. In order of priority it:
  1. maximises scheduled jobs;
  2. minimises days outside the window;
  3. minimises travel time.

  Two ways of running it:
  - **CP-SAT month:** the whole month at once, total budget 300 s, seed 42, 1 worker, warm-started.
    With the full travel matrix this model has about 0.9 million variables, so the evaluation runs
    it in a child process that is stopped after a wall-clock cap (see Results).
  - **CP-SAT weekly (rolling horizon):** one Mon-Fri week at a time, 60 s per week, warm-started from
    the baseline built for that week. A week is offered every unscheduled job whose window has opened
    (including late jobs carried forward); the routes found are then fixed and the next week solved.

  - **Warm start:** a new, optional *warm start* gives stage 1 the baseline's schedule as a solution
    hint. The hint is completed by solving a copy of the model with the baseline's routes fixed. A hint
    adds no constraint and does not change the model or the baseline.
  - **Why it was added:** without it, the solver did not find a good solution in the budget on this
    92-job, 126-team-day model.
  - **Cold start also reported:** a cold-start run is reported too.

## Results

Stage 8a run on 15 December 2026: Windows 11, Python 3.14.7, OR-Tools 9.15.6755. The command was
`python scripts/evaluate_november.py --time-limit 300 --week-limit 60 --month-cap 1200 --seed 42 --workers 1`.
These results replace the stage 8 part A figures. Those used a soft window start and a travel matrix
without cross-group legs, so they are not comparable.

**Solver setting:** CP-SAT presolve is switched off (`OptimizerConfig.presolve=False`, default on). With
the full matrix, a first run with presolve on returned **no CP-SAT schedule at all**: every whole-month
and every weekly stage 1 ended UNKNOWN. A probe on week 1 showed why. Presolve took about 43 s before
the (feasible) baseline hint was even loaded, longer than the time stage 1 gets. With presolve off,
the hint is loaded in about 2 s. This is a solver setting, not a model change.

### Comparison: 2 crews × 3 drones (the assumed fleet)

| Metric | MANUAL (recorded) | Rule baseline | CP-SAT month | CP-SAT weekly |
| --- | --- | --- | --- | --- |
| Jobs scheduled | 92 of 92 | 92 of 92 | 92 of 92 | 92 of 92 |
| Jobs before window start (hard) | **0** | 0 | 0 | 0 |
| Jobs inside window (±5 d) | 91 of 92 | 92 of 92 | 92 of 92 | 92 of 92 |
| Late jobs (after window end) / lateness days | 1 / 9 | 0 / 0 | 0 / 0 | 0 / 0 |
| Drone-days used | 26 | 22 | 22 | 22 |
| Travel legs (missing) | 118 (0) | 114 (0) | 114 (0) | 114 (0) |
| Road km | **4,145** | 4,330 | 4,330 | 4,330 |
| Travel hours | **78.2** | 81.7 | 81.7 | 81.7 |
| Estimated cost | unknown (no cost rates) | unknown | unknown | unknown |
| Checker: checks failed | resources (2), working limits (12) | none | none | none |
| Breaches listed | 6 routes over the 10 h day, 2 shared crews | none | none | none |

### 2 crews × 2 drones

| Metric | Rule baseline | CP-SAT month | CP-SAT weekly |
| --- | --- | --- | --- |
| Jobs scheduled / inside window / late | 92 / 92 / 0 | 92 / 92 / 0 | 92 / 92 / 0 |
| Drone-days, road km, travel hours | 22, 4,330, 81.7 | 22, 4,330, 81.7 | 22, 4,330, 81.7 |
| Checker | all pass | all pass | all pass |

No job is lost with one drone fewer. As before, with 2 crews the third drone is never needed.

### Sensitivity: 3 crews × 3 drones

| Metric | MANUAL (recorded) | Rule baseline | CP-SAT month | CP-SAT weekly |
| --- | --- | --- | --- | --- |
| Jobs scheduled / inside window / late | 92 / 91 / 1 (9 days) | 92 / 92 / 0 | **no schedule** (see below) | 92 / 92 / 0 |
| Jobs before window start (hard) | 0 | 0 | - | 0 |
| Drone-days used | 26 | 24 | - | 24 |
| Road km / travel hours | 4,145 / 78.2 | 4,590 / 86.6 | - | 4,590 / 86.6 |
| Breaches listed | 6 routes over the 10 h day | none | - | none |

With three crews, the manual plan's two shared-crew breaches disappear. Its 6 overruns remain.

### Solver status

**CP-SAT month** (300 s budget, warm start):

| Fleet | Model | Stage 1: max jobs | Stage 2: min days outside window | Stage 3: min travel | Overall |
| --- | --- | --- | --- | --- | --- |
| 2 crews × 3 drones | 126 team-days, 816,372 arcs | OPTIMAL (92) | OPTIMAL (0) | UNKNOWN (stage 2 solution kept) | feasible, optimality not established (329 s) |
| 2 crews × 2 drones | 84 team-days, 544,248 arcs | OPTIMAL (92) | OPTIMAL (0) | FEASIBLE (294,123 s = 81.7 h; bound 29,192 s) | feasible, optimality not established (332 s) |
| 3 crews × 3 drones | 189 team-days, 1,224,558 arcs | UNKNOWN | not run | not run | **no solution within limits**; the baseline-hint completion itself ended UNKNOWN |

**CP-SAT weekly** (60 s per week, warm start from that week's baseline, earlier weeks fixed):

| Fleet | Week | Jobs offered | Scheduled | Stage 1 / 2 / 3 | Status |
| --- | --- | --- | --- | --- | --- |
| 2 × 3 | 2-6 Nov | 61 | 47 | FEASIBLE / OPTIMAL / FEASIBLE | feasible, optimality not established |
| 2 × 3 | 9-13 Nov | 43 | 42 | FEASIBLE / OPTIMAL / FEASIBLE | feasible, optimality not established |
| 2 × 3 | 16-20 Nov | 3 | 3 | OPTIMAL / OPTIMAL / OPTIMAL | optimal for the stated model |
| 2 × 3 | 23-27 Nov, 30 Nov | 0 | 0 | - | no jobs offered |
| 2 × 2 | 2-6 / 9-13 / 16-20 Nov | 61 / 43 / 3 | 47 / 42 / 3 | as for 2 × 3 | as for 2 × 3 |
| 3 × 3 | 2-6 Nov | 61 | 61 | OPTIMAL / OPTIMAL / FEASIBLE | feasible, optimality not established |
| 3 × 3 | 9-13 Nov | 29 | 29 | OPTIMAL / OPTIMAL / FEASIBLE | feasible, optimality not established |
| 3 × 3 | 16-20 Nov | 2 | 2 | OPTIMAL / OPTIMAL / OPTIMAL | optimal for the stated model |

Every warm-start hint was completed as OPTIMAL, except the 3-crew whole month. Weekly run times were
125-128 s per fleet in total.

### Interpretation

- **Hard window start:** no manual flight broke it (0 of 92). The planners never flew a farm more than
  5 days before its planned date. With the start hard, the model plans no longer fly farms early, so
  all three model plans keep **92 of 92** farms in the window (75 under the old soft start). The
  manual plan keeps 91, with one farm 9 days late.
- **Travel, now known for every plan:** the manual plan travels **less** than the model plans: 4,145 km
  and 78.2 h against 4,330 km and 81.7 h (−4%). It uses that in fewer, longer days that mix farm
  groups. Six of its routes exceed the 10 h field day, which the model plans are not allowed to do.
  The model plans use 22 drone-days against 26.
- **Optimizer:** in every case where CP-SAT returned a schedule, it was **identical to the rule
  baseline**: the same day, crew-drone pair and stop order for all 92 jobs. Stages 1 and 2 proved
  that 92 jobs and 0 days outside the window are the best possible. Stage 3 (travel) did not improve
  on the baseline within the budget; its lower bound (for 2 drones) is far below the incumbent, so
  whether shorter routes exist is **not established**. No optimisation advantage is claimed.
  *Rerun note (stage 9, 15 December 2026):* a fresh-clone rerun gave a different valid CP-SAT weekly 2×2 plan
  (23 drone-days, 4,520 km) because that solve stops on a time limit; see [reproducibility.md](reproducibility.md).
- **Weekly vs month:** the weekly solve gives the same plan in about 2 minutes, against about
  5.5 minutes for the whole month. It also returns a plan for 3 crews, where the whole month found
  none. Each week is small enough for the hint to load; the 3-crew month model (1.2 million arcs) is
  not.
- **Crews and drones:** with 2 crews, 2 drones suffice under these assumptions. A third crew adds
  drone-days (24) and travel (4,590 km), because the baseline fills each day with all available crews.
  It does not improve any window metric, which is already at its best.
- **Cost:** no comparison is possible without cost rates.

## Limitations

- **Manual plan:** the manual plan had information the model does not. Planners knew:
  - the weather, holidays, crew leave and vehicle availability;
  - client requests, and processing and reporting deadlines;
  - which farms needed overnight stays.

  A model plan that looks "better" on these metrics may be infeasible in reality. A manual breach of a
  model constraint is a mismatch with the model, not necessarily a mistake.
- **Not modelled:** public holidays (November 2026 has at least one public holiday in Sri Lanka),
  weather, pilot leave and overnight trips. The G06 cluster is planned as an overnight trip in the
  proposed groups.
- **Travel:** distances are straight-line × 1.22 at 53 km/h, rounded to 5 km. Farms within about 2 km
  of each other get 0 km / 0 h legs, which understates short hops. The full matrix (student decision,
  15 December 2026) allows approximate reconstruction of relative farm positions; rounding is the
  mitigation.
- **Reconstructed manual details:** stop order, crew assignment and some drone assignments are
  reconstructed, so the manual travel and overrun figures are approximate.
- **Costs:** no cost rates are available in the shareable data, so no cost comparison is possible.
- **Due dates:** they come from the plan-source planned dates, which were made by the same planners.
  They are not independently approved service due dates. The ±5-day window with a hard start is an
  approved planning assumption for the anonymised records (student decision, 15 December 2026); it is
  not confirmed as a contractual rule.
- **Weekly horizon:** each week is solved without knowledge of later weeks, and earlier weeks are never
  revised. A whole-month optimum could differ.
- **Fleet assumption:** the 2-crew assumption is the binding resource. With 2 crews, a third drone
  cannot add capacity in this model. The 2-drone variant tests the fleet under that assumption only.
  The 3-crew row is a sensitivity case, not an approved fleet. On 17 November the records show three
  flights on one day (drones D1 and D2 and one with no drone recorded), so at least three crews flew.
- **Solver:** a FEASIBLE stage is not proven optimal, and UNKNOWN is not infeasible. Presolve is off in
  this evaluation (see Results); with it on, no CP-SAT schedule was returned in the budget. The budget is wall-clock
  time, so even with 1 worker and a fixed seed, a slower or faster machine (or a different budget)
  can stop the search at a different point and give a different plan.
