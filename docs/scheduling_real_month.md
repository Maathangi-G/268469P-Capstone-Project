# Scheduler evaluation on a real month (November 2026, anonymised)

Development stage 8, part A (December 2026).
- Code: `src/agriflight/scheduling/month_scenario.py` (scenario builder) and
  `src/agriflight/scheduling/month_eval.py` (manual-plan scoring and comparison).
- Scripts: `scripts/build_november_scenario.py` and `scripts/evaluate_november.py`.
- Inputs: `data/shareable/` only, plus the assumptions in
  `examples/scheduling_real_month/nov2026_assumptions.json`.
- Scenarios: `data/shareable/scenarios/nov2026/` (3 drones) and `nov2026_2drones/`.
- Outputs: `reports/scheduling_nov2026/` (git-ignored).

The results are draft planning comparisons. They are not dispatch authorisation and not a claim of
savings.

## Question

Given the farms that were actually flown in November 2026, how do these three plans compare on the same
model and the same scoring?
- **MANUAL:** the recorded flights.
- **Rule baseline:** the existing rule-based scheduler.
- **CP-SAT:** the existing optimizer.

A second question: could the same work be scheduled with one drone fewer?

## Scenario (all assumptions are in `scenario.json`)

| Item | Value | Source |
| --- | --- | --- |
| Jobs | the 92 farms flown in November 2026 (`flights.csv`), one job per farm | data |
| Due date | the farm's planned date in `plan_vs_actual.csv` (`plan` source; the row completed on the November flight date). All 92 farms have one. | data |
| Window | due date ± 5 days (the cadence window in the assumptions), **soft**: reported, never used to exclude a job. Windows are not clipped to November. | student assumption |
| Horizon | 1-30 November 2026; Mon-Fri working days (21 days) | student assumption |
| Field day | 10 h, 07:00-17:00, travel included; no separate break | student assumption |
| Fleet | 2 crews (each with one vehicle) × 3 drones = 6 crew-drone bundles. Each crew, vehicle and drone is reserved for the whole day, so at most 2 bundles operate per day, on different drones. | student assumption |
| Flying time | area ÷ 70 ha/h + 0.25 h setup per farm | student assumption |
| Travel | `travel_matrix.csv` (base-to-farm and same-group pairs; road km rounded to 5 km, time to 0.25 h). Each published pair is used in both directions. **Pairs not published are missing routes, never zero.** | data + assumption (symmetry) |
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

  Manual routes are timed without the 10 h limit, so overruns are reported, not dropped. Legs between
  farms of different groups are not in the travel matrix: they stay missing, and the travel totals say
  how many legs are unknown.
- **Rule baseline:** unchanged (`rule_baseline.py`).
- **CP-SAT:** unchanged model and objective. In order of priority it:
  1. maximises scheduled jobs;
  2. minimises days outside the window;
  3. minimises travel time.

  It runs with a total budget of 300 s, seed 42 and 1 worker.
  - **Warm start:** a new, optional *warm start* gives stage 1 the baseline's schedule as a solution
    hint. The hint is completed by solving a copy of the model with the baseline's routes fixed. A hint
    adds no constraint and does not change the model or the baseline.
  - **Why it was added:** without it, the solver did not find a good solution in the budget on this
    92-job, 126-team-day model.
  - **Cold start also reported:** a cold-start run is reported too.

## Results

Run on 15 December 2026: Windows 11, Python 3.14.7, OR-Tools 9.15.6755. The command was
`python scripts/evaluate_november.py --time-limit 300 --seed 42 --workers 1 --cold-also`.

### Comparison (3 drones, 2 crews)

| Metric | MANUAL (recorded) | Rule baseline | CP-SAT (warm start) | CP-SAT (cold start) |
| --- | --- | --- | --- | --- |
| Jobs scheduled | 92 of 92 | 92 of 92 | 92 of 92 | 7 of 92 |
| Jobs inside their window (±5 d) | **91 of 92** | 75 of 92 | 75 of 92 | 7 of 92 |
| Days outside window (sum) | **9** | 67 | 67 | 0 |
| Working days used | 16 | 11 | 11 | 3 |
| Drone-days used | 26 | **21** | **21** | 3 |
| Travel legs (missing from matrix) | 118 (**20 missing**) | 113 (0) | 113 (0) | 10 (0) |
| Road km | unknown: 3,985 over the 98 known legs | **3,615** | **3,615** | 245 |
| Travel hours | unknown: 73.50 over the 98 known legs | **66.00** | **66.00** | 4.75 |
| Estimated cost | unknown (no cost rates) | unknown | unknown | unknown |
| Checker: checks failed | route continuity (20), resources (2), working limits (2) | none | none | none |
| Constraint breaches listed | 20 missing legs, 2 shared resources, 1 overrun | none | none | none |

**Solver status per stage:**

| Run | Stage 1: max jobs | Stage 2: min days outside window | Stage 3: min travel | Overall |
| --- | --- | --- | --- | --- |
| 3 drones, warm start | OPTIMAL (92; bound 92) | FEASIBLE (67; bound 0) | FEASIBLE (237,600 s = 66.0 h; bound 16,200 s) | feasible, optimality not established (307 s) |
| 3 drones, cold start | FEASIBLE (7; bound 92) | OPTIMAL (0, given 7 jobs) | FEASIBLE (17,100 s; bound 0) | feasible, optimality not established (304 s) |
| 2 drones, warm start | OPTIMAL (92; bound 92) | FEASIBLE (67; bound 0) | FEASIBLE (237,600 s; bound 52,200 s) | feasible, optimality not established (304 s) |

- **Model size:** 126 team-days, 11,592 job-visit variables and 97,524 arc variables. The baseline
  hint was completed as OPTIMAL in both warm-start runs.
- **Budget overrun:** the runs exceeded the 300 s budget slightly, because the hint completion and
  model building are not counted inside the stage limits.

### Manual-plan breaches (listed, not hidden)

| Date | Bundle (reconstructed) | Breach |
| --- | --- | --- |
| 2-12 November (10 drone-days) | TEAM1_D2, TEAM2_D3 | 20 legs between farms of different proposed groups; not in the travel matrix, so the time and distance of those legs are unknown |
| 17 November | TEAM1_D3 | three drones flew; with 2 crews assumed, crew TEAM1 and its vehicle are counted twice (2 breaches). So at least three crews worked that day, which contradicts the 2-crew assumption. |
| 20 November | TEAM1_D1 | a 7-farm G06 route (the overnight cluster) would return 146 min after the 10 h day. It was probably part of an overnight trip, which the model does not represent. |

Reconstruction notes:
- 14 flights had no recorded drone (17-20 November) and were given D1 or D3.
- On one day (17 November) more routes flew than the 2 assumed crews.

### 2-drone variant

- **Jobs lost:** none. With 2 drones, the baseline and CP-SAT schedule all 92 jobs. That is **0 jobs
  that become unschedulable**, with the same window, drone-day and travel figures as with 3 drones.
- **Why:** with 2 crews the third drone is never used, even in the 3-drone runs. The baseline used
  only TEAM1_D1 and TEAM2_D2. Under these assumptions, crews, not drones, are the binding resource.
- **What it does not show:** the result does not show that the company could drop a drone. The
  records show three drones flying on 17 November, and the model leaves out holidays, weather, leave,
  maintenance and overnight trips. These are exactly the things a spare drone covers.

### Interpretation

- **Capacity:** under the stated assumptions, November's 92 farms fit into 11 working days and
  21 drone-days for 2 crews. The records used 16 days and 26 drone-days. This is consistent with the
  low utilisation found in stage 6. It is a statement about the model, not proof that the month
  could have been flown that way.
- **Windows:** the manual plan kept 91 of 92 farms inside ±5 days of their planned date. The model
  plans kept 75. The baseline's rule (earliest due date, fill each day) flies everything by
  16 November, so 17 farms are flown **early**, none late. The planned dates were set by the same
  planners, so the manual plan has an in-built advantage on this metric.
- **Travel:**
  - **Model plans:** 3,615 km and 66 h, all legs known.
  - **Manual plan:** its 98 known legs alone already total 3,985 km and 73.5 h, and 20 legs are
    unknown. That figure uses a reconstructed (nearest-neighbour) stop order, so the true manual
    figure could be higher or lower.
  - **Fairness:** the model plans can only chain farms of the same proposed group. The manual plan
    also includes an overnight G06 trip, which the model would split into day trips.
- **CP-SAT:**
  - **Warm start:** stage 1 proved that all 92 jobs can be scheduled. It did not improve the window
    objective within the budget: it returned the baseline's dates, and differs only in which of the
    two crews takes 11 jobs on the same day.
  - **Cold start:** it found only 7 jobs.
  - **Conclusion:** the optimizer in its current form does not scale to a full month within 5
    minutes on one worker. No optimisation advantage is claimed. A month-level model needs
    decomposition, for example by week or by group, or a longer budget.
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
- **Travel:** the matrix has only base-to-farm and same-group pairs, rounded to 5 km / 0.25 h. Some
  same-group legs are therefore 0 h, which understates short hops. Manual days that mix groups have
  unknown legs. The model plans cannot mix groups within a route, except through the base on separate
  days.
- **Reconstructed manual details:** stop order, crew assignment and some drone assignments are
  reconstructed, so the manual travel and overrun figures are approximate.
- **Costs:** no cost rates are available in the shareable data, so no cost comparison is possible.
- **Due dates:** they come from the plan-source planned dates, which were made by the same planners.
  They are not independently approved service due dates. The ±5-day window is the cadence window from
  the assumptions; it is not confirmed as a contractual rule.
- **Fleet assumption:** the 2-crew assumption is the binding resource. With 2 crews, a third drone
  cannot add capacity in this model. The 2-drone variant tests the fleet under that assumption only.
- **Solver:** a FEASIBLE stage is not proven optimal, and UNKNOWN is not infeasible. The budget is wall-clock
  time, so even with 1 worker and a fixed seed, a slower or faster machine (or a different budget)
  can stop the search at a different point and give a different plan.
