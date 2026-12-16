# AI-assistance and decision log

This log records how an AI coding assistant (Claude, model `claude-opus-5-5`,
running in Claude Code in VS Code) was used in this capstone. It separates:

- **AI-generated**: code, data or text written by the assistant.
- **AI decision**: a design choice the assistant made on its own judgement
  (not specified by the student). These need the student's review.
- **Student input**: instructions, requirements or business context the
  student provided.
- **Student action**: something the student did themselves: reviewed, changed,
  ran, verified or approved. Recorded **only when the student reports it**.

The assistant adds AI entries. Student-action entries are written or confirmed
by the student. Commits made with AI help carry a `Co-Authored-By: Claude`
trailer. Published history is not rewritten to remove it.

---

## 2026-11-24 - Session 1: foundation milestone (v0.1.0)

### Student input
- Requested a working "AgriFlight AI - Data Readiness Dashboard" with a synthetic
  dataset, loading and validation modules, a Streamlit dashboard, tests, docs,
  and commits pushed to the existing GitHub repository. Supplied the business
  context: varying onboarding dates, a 30-day +/-5-day target with unconfirmed
  scope/anchor/completion rules, distinct record kinds, and the
  `monitoring_interval_days` caveat. Specified what must not be done (no model,
  labels or claimed improvements).
- That brief explicitly authorised committing and pushing.

### AI-generated
- All files in commits `0d1edb7`, `ab9c9d5`, `790dbeb` and `b1b94cb`: package code
  (`src/agriflight/`), dashboard (`app/app.py`), synthetic dataset and its README,
  tests (45), `README.md`, `CLAUDE.md`, `docs/architecture.md`,
  `docs/data_contract.md`, `docs/technical_checkpoint.md`, `.gitignore`,
  `pyproject.toml`, `.streamlit/config.toml`.
- The synthetic rows were written from scratch by the assistant. They were not
  derived from company records.
- Commit messages, and the commit and push themselves (under the student's
  configured Git identity, with the Co-Authored-By trailer).

### AI decisions (not specified by the student; pending student review)
| # | Decision | Alternatives considered |
| --- | --- | --- |
| D1 | Used +/-5 days (student brief) and documented that the submitted proposal said approximately +/-3. | Use +/-3 from the proposal; ask first. |
| D2 | Demo-schema rule: `planned_visit` requires `planned_date`; `capture_observation` requires `actual_date`; `trial_visit` requires neither. | Make all dates optional; require at least one date on every row. |
| D3 | `client_id` value optional (e.g. a prospective trial client). | Make it required. |
| D4 | `area_ha` may be 0; only negative or non-numeric values are errors. | Treat 0 as a warning. |
| D5 | Dates accepted only as strict `YYYY-MM-DD`. Other formats (e.g. `01/02/2026`) are invalid, not guessed. | Lenient parsing (ambiguous day/month). |
| D6 | `data_origin` other than `synthetic_demo` is a warning (privacy reminder), not an error. | Reject the file; ignore the field. |
| D7 | Added `schema.py` (single schema definition), `project_status.py` and a headless app smoke test beyond the suggested structure. | Keep rules inside the loader/validator; no app test. |
| D8 | Streamlit configured as headless, localhost-only, with usage statistics off. | Streamlit defaults (listens on the LAN, auto-opens a browser). |
| D9 | Grouped the work into 4 commits (the fourth for a Windows install note). | 3 commits as suggested in the brief. |

### AI verification (performed by the assistant, not the student)
- `python -m pytest`: 45 passed (Windows 11, Python 3.14.7).
- Server startup health check `ok` on 127.0.0.1; not reachable on the LAN address.
- Fresh clone following the README: install, 45 passed, startup OK. A first
  attempt in a long folder path failed (Windows path limit).
- Scanned the files to be committed for confidential terms. Confirmed that the
  private ZIP and raw data were not tracked. Verified the remote `main` at `b1b94cb`.

### Incidents
- A non-headless Streamlit launch auto-installed a "developing-with-streamlit"
  skill into the user profile (`~/.agents/skills`, `~/.claude/skills`). It was
  outside the repository and was reported to the student. Not removed: awaiting
  the student's decision. The config was switched to headless afterwards.

### Student actions
- _None recorded yet._ Manual browser testing of the dashboard and review of
  decisions D1-D9 are outstanding.

---

## 2026-11-25 - Session 2: working agreement

### Student input
- From now on: work in small, reviewable increments. Before committing or pushing,
  explain the logic, alternatives, tests and limitations. Let the student inspect
  and run the changes, then wait for approval. Maintain this log accurately.
  Do not rewrite history to conceal AI involvement.

### AI-generated
- This log file (`docs/ai_assistance_log.md`): uncommitted, awaiting student review.

### Student actions
- _None recorded yet._

---

## 2026-11-25 - Session 3: read-only requirements review

### Student input
- Requested a read-only review of `Agri-Flight_AI_268469P.pdf` against the code, and named that file as
  the submitted proposal.

### AI work
- First search: the named file was not yet in the workspace. The assistant reported this and did not
  guess between three different drafts. It also corrected itself: in Session 1 it had called a draft
  "the submitted proposal" without confirmation.
- After the file was added, the assistant confirmed by SHA-256 that it is byte-identical to the
  draft used in Session 1, then produced the requirements extraction, classification and cadence
  comparison (proposal +/-3 days vs operational +/-5 days, kept separate). No files were changed.

### Student actions
- _None recorded._

---

## 2026-11-25 - Session 4: milestone 2, read-only operational dataset integration

### Student input
- Specified the milestone: explicit data modes, `AGRIFLIGHT_DATA_DIR`, the tables to integrate, the
  four views, budget safeguards, privacy rules, tests and documentation. No commit or push without
  approval.
- Corrected the dataset location to `Capstone_Project/Dataset/AgriFlight_Integrated_v0_2`
  (outside the repository) after the assistant reported that the first suggested path did not exist.
- Stated that the multi-day completion details are unknown.

### AI work (all uncommitted, awaiting student review)
- Inspected the repository (tests before changes: 45 passed) and the package's README, handoff note,
  schema, supplied validation report, manifest, privacy audit and validator script. Profiled column
  types and categories (aggregate output only).
- Re-ran the package's validator in memory, without writing a report: same outcome as the supplied
  report. Verified the manifest hashes. Neither the package nor its reports were modified.
- Wrote `src/agriflight/operational/` (contract, loader, validation, summaries, session),
  `app/operational_views.py`, changes to `app/app.py` and `project_status.py`, fictional test fixtures,
  four new test files, an extended app smoke test, and documentation updates.
- Corrected one of its own test assertions during development (it matched text that legitimately
  appears on the Project Status tab).

### AI decisions (pending student review)
| # | Decision | Alternatives considered |
| --- | --- | --- |
| D10 | The mode selector is a sidebar selectbox, with synthetic as the default. | A radio button (would have changed the existing test's widget order); auto-switching when the variable is set (rejected by the brief). |
| D11 | New paths are named "operational", not "private". | Naming them "private" (the existing `.gitignore` pattern `*private*` would hide them from Git). |
| D12 | Cache: in-memory `session_state`, keyed on package path plus file size/mtime, cleared in synthetic mode. | `st.cache_data` (shared across sessions); no cache (about 1 s reload per interaction). |
| D13 | Discrepancy threshold LKR 1, matching the package's own reconciliation tolerance. | Any non-zero difference (would count 1e-06 rounding noise). |
| D14 | The monthly time series shows a continuous range including zero months, with a caption saying zero is not a missed visit. | Showing only months that have records. |
| D15 | Person tokens are hidden in observation, fuel-trip and accommodation views. | Showing them (not needed for this milestone). |
| D16 | The app does not import or run the package's own scripts. | Running `validate_dataset.py` from the app. |

### AI verification (performed by the assistant, not the student)
- Test suite after changes: 94 passed.
- Headless app run against the real package: all private-mode tabs and the selectors tested rendered
  without exception.
- Server startup with the variable set: health check `ok`, localhost only.
- Package integrity after the runs: manifest hashes unchanged, no files added.

### Student actions
- 2026-11-25: the student reported completing **manual browser verification** of the private dataset
  integration. The assistant did not observe this verification; it is recorded as the student's own statement.
- Review of decisions D1-D16 and approval to commit: not yet given at that point (approval recorded below).

### Pre-commit verification (assistant, 2026-11-25, at the student's request)
- Boolean parsing: `True`/`False` parse correctly. Blank and whitespace-only become unknown. Other text
  (`true`, `FALSE`, `1`, `0`, `yes`, `nan`) becomes unknown and is reported as `invalid_boolean`.
  Surrounding whitespace is trimmed (`" True "` -> True). All 11 boolean columns in the real package
  contain only the exact text `True`/`False`.
- LKR 1 threshold reviewed against the real data. Per-record arithmetic: every non-zero
  reported-minus-recomputed difference is below LKR 0.00001 (floating-point noise; within tolerance,
  not an exact match). Separately, the package's supplied subtotal reconciliation contains one
  subtotal mismatch, well above LKR 1. It is a preserved source issue, so not all subtotals agree.
  On the current data, any threshold between 0.00001 and 100 gives the same per-record counts.
- Test suite: 94 passed.
- Privacy scan of the 38 proposed public files against every distinct value in the 44 package CSVs:
  no real opaque IDs, no absolute paths, emails, coordinates or company names. The matches were schema
  vocabulary (table names, category codes reused in fictional fixtures), common calendar dates and
  round numbers, and the anonymous label format example `Farm 001`.
- Git: no private dataset file is tracked or appears anywhere in the commit history. A copy of the
  package placed inside the repository would be ignored. `Data.ipynb` remains staged and excluded
  from the proposed commit.

### Student decisions and approval (2026-11-25, as stated by the student)
- **Boolean parsing:** keep whitespace trimming (`" True "` / `" False "` parse after trimming). Raw
  values are preserved, blank stays unknown, and unsupported non-blank values still produce
  `invalid_boolean`.
- **Budget tolerance (D13):** keep LKR 1 as the discrepancy-reporting tolerance, with the documented
  boundary behaviour. Show the full reported value, recomputed value and difference. A difference within
  tolerance must not be described as an exact match. Missing amounts stay unknown.
- **Label example:** keep the generic `Farm 001` example; no real records or identifying information
  in examples.
- **Approval:** to commit and push the 24 listed integration files to `main`, subject to final checks.
- Not stated by the student: individual review of the other decisions (D1-D12, D14-D16), or any code
  review or browser check beyond the browser verification reported above.

### Changes made after approval (assistant, at the student's request)
- Clarified the budget wording in `app/operational_views.py` and `docs/operational_dataset.md`:
  per-record arithmetic differences are kept separate from the package's subtotal reconciliation, and
  not all subtotals agree. Documented the accepted boolean trimming behaviour in
  `docs/operational_dataset.md` and the loader docstring. No behaviour changes.
- Committed as `1b0e9d9` (24 files, scoped `--only` commit; `Data.ipynb` left staged) and pushed to
  `origin/main` under the approval above.

---

## 2026-11-25 - Session 5: milestone 3, EDA, coverage feasibility and guarded baseline

### Student input
- Specified the milestone: reproducible EDA (completeness, history, gaps between recorded capture dates, area
  evidence, overlap), a coverage-target feasibility report, a feature-availability review, a guarded
  historical-mean baseline, one app view plus a script, private outputs only in `..\Analysis_Private\eda_v0_1`,
  fictional-fixture tests and documentation. No staging, commit or push before review.
- Restated that the multi-day allocation details are unknown.

### AI work (uncommitted, awaiting student review)
- Inspected the repository (tests before changes: 94 passed) and profiled the six additional tables
  (aggregate output only). Recalculated the target findings from the files rather than hardcoding them.
- Extended the existing contract and validation: an "analysis" role for the new tables, a "template" role
  in which zero rows are valid, extra foreign keys, and a check of the overlap review's division-or-unit
  reference. No second loader was written.
- Wrote `operational/eda.py`, `operational/coverage.py`, `operational/eda_report.py`,
  `baselines/baseline.py`, `scripts/run_eda.py`, the *EDA & coverage readiness* tab, fixture extensions,
  five new test files and documentation (`docs/eda_methodology.md` and updates).
- Ran the script on the real package. 26 private files were written to `..\Analysis_Private\eda_v0_1`.
  The package's manifest hashes are unchanged.
- Defects found and fixed by the assistant: a nullable-dtype error in the finiteness check; a test that
  mixed exclusion reasons across sources; and the new `models/` package, which was hidden by the
  repository's `models/` ignore rule (renamed to `baselines/`).

### AI decisions (pending student review)
| # | Decision | Alternatives considered |
| --- | --- | --- |
| D17 | Eligibility requires observed category + finite non-negative value + explicit verified flag + any eligibility flag + valid date; a verified zero is eligible. | Accepting numeric values without a verification flag (would treat unverified values as labels). |
| D18 | Sources without a verification column (e.g. trial extent) are never eligible. | Treating trial extent as observed daily coverage (a trial job is not daily capacity). |
| D19 | Gaps are per layer and operation unit, using distinct dates, with neutral length bands up to 180+ days. | Per division (identity links are not approved); bands around 30 days (would suggest cadence labels). |
| D20 | Only an explicit `confirmed_duplicate` resolution counts as a confirmed duplicate. | Inferring confirmation from other resolution text. |
| D21 | The feature-availability classification (three classes) is an AI-proposed review aid, **provisional** and not validated. | No classification. |
| D22 | The baseline is not fitted on real data even if eligible records appear later; fitting needs a separate approved split. | Auto-fitting whenever eligible rows exist. |
| D23 | The app view never writes files; only the script exports, to a validated folder outside any Git repository. | An export button in the app. |
| D24 | Charts are exported as Altair HTML (already installed with Streamlit). | Adding matplotlib as a new dependency. |

### AI verification (performed by the assistant, not the student)
- Test suite after changes: 131 passed.
- Headless app run on the real package: the new tab and all layer selections rendered without exception.
  The blocked status and the baseline status were displayed.
- Server startup: health `ok`, localhost only.

### Student actions
- 2026-11-27: the student **approved committing and pushing** this milestone, subject to final checks
  (stated by the student).
- Not stated by the student: review of the new code, manual browser checks of the new tab, or individual
  review or validation of decisions D17-D24. D21 remains provisional.

### Status at commit (as recorded by the assistant)
- EDA was executed on operational records; the results are private, in `..\Analysis_Private\eda_v0_1`.
- Coverage-target eligibility is zero in the inspected package.
- `HistoricalMeanBaseline` is implemented and tested with fictional fixtures only.
- It has not been fitted or evaluated on operational targets.
- No real predictive-performance results are available.
- Correction: the milestone changes 26 files (15 modified, 11 new), not 27 as first reported by the assistant.
- Committed as `244ecac` (26 files, scoped `--only` commit with a `Co-Authored-By: Claude Opus 5.5` trailer)
  and pushed to `origin/main` under the approval above.

---

## 2026-11-27 - Session 6: milestone 4, rule-based scheduling baseline

### Student input
- Specified the milestone: a deterministic rule-based scheduling baseline with explicit input contracts, a
  fictional scenario, cost estimates without double counting, an independent checker, one app view and a
  script. Kept separate from the coverage baseline. No staging, commit or push before review.
- New standing instructions for future work: no automatic staging, committing or pushing; **no
  `Co-Authored-By: Claude` trailer on future commits**; show the proposed file list and full commit
  message before approval; keep this log truthful.
- Asked the assistant to merge `{"attribution": {"commit": ""}}` into the repository's untracked
  `.claude/settings.local.json`.

### AI work (uncommitted, awaiting student review)
- Inspected the repository (tests before changes: 131 passed) and the existing private input templates
  (`pilot_availability_template` and `physical_vehicle_template`, both empty; not used as inputs).
- Wrote `src/agriflight/scheduling/` (contracts, rule_baseline, costs, checker, outputs),
  `app/scheduling_view.py`, a new synthetic-mode tab in `app/app.py`, `scripts/run_schedule.py`, the
  fictional `examples/scheduling_demo/` scenario and its generator, two test files plus a fixture builder,
  and documentation (`docs/scheduling_baseline.md` and updates). The private dataset was not used.
- Claude Code settings: version 2.1.332 supports `attribution.commit` (its bundled schema says an empty
  string hides attribution). No managed policy file exists. Created the repository's
  `.claude/settings.local.json` containing only that setting (no earlier file existed) and added it to
  `.gitignore`. Whether it is loaded could not be verified inside this session, which was opened at the
  parent workspace folder.
- Corrected one of its own test expectations (an arithmetic error in an expected cost total).

### AI decisions (pending student review)
| # | Decision | Alternatives considered |
| --- | --- | --- |
| D25 | Bundles are processed in bundle_id order each day, and a resource used by an earlier bundle blocks later bundles that day. | Rejecting overlapping bundles at input (would forbid valid alternate team compositions). |
| D26 | Candidate order: earliest planning due date, then travel minutes from the current location, then job_id. | Nearest-neighbour first (ignores due dates). |
| D27 | Break rule: one break once the day exceeds the threshold, placed after the first job ending past it (else after the last job); never mid-job. | Fixed clock-time break; break inside a job. |
| D28 | A missing availability row means "not available". | Treating missing as available (would invent availability). |
| D29 | Cost levels: trip and vehicle-day once per bundle-day route; km over all legs; person-day rates times pilot count; fuel not added when an all-inclusive rate applies. | Per-job allocation of vehicle-day costs. |
| D30 | Due-date deviation is reported under both ±5 and ±3; the preferred window is reported separately and never excludes a job. | Treating ±5 as a hard window. |
| D31 | The demo scenario lives in `examples/` (not `data/sample/`, which `.gitignore` restricts). | Adding `.gitignore` exceptions. |

### AI verification (performed by the assistant, not the student)
- Test suite after changes: 171 passed.
- Fictional demo run: 7 of 11 jobs scheduled; all independent checks passed.

### Focused review requested by the student (2026-11-27)
- The student asked for clarification of JOB_09's date windows, the cost label and the resource policy,
  with no new features.
- Finding (assistant): the calculations were correct, but the assistant's report wording was ambiguous.
  "2 days outside its preferred window" referred to the job's own supplied window; "within ±5 but not ±3"
  referred to the windows around the due date.
- Changes (assistant), all to labels and coverage:
  - The assignments output now has distinct columns: the signed offset from the due date; the operational
    ±5 and proposal ±3 windows with deviation = max(0, |offset| − tolerance); and the job's own preferred
    window (signed deviation, never replaced by a formula). The redundant true/false columns were removed.
  - The resource-reservation rule was added to the assumptions output.
  - View and documentation wording was updated: known estimated cost is not a complete budget; whole-day
    resource reservation is a conservative version-1 restriction with no within-day handover.
  - Tests were added for window boundaries (early and late at ±3, ±5 and beyond), a JOB_09 regression
    check, a signed custom-window check, and an explicit zero-cost rate versus a missing rate.
- Resource policy confirmed from the code: resources are reserved for the whole day only when their
  bundle actually receives a job; bundles are taken in bundle_id order. Handovers were not implemented.
- Test suite after these changes: 181 passed.

### Student actions
- 2026-11-27: the student **approved committing and pushing** this milestone, limited to the 34 listed
  files (stated by the student).
- Not stated by the student: review of the implementation code, manual browser checks of the new tab, or
  individual review of decisions D25-D31.

### Limitations at commit (as recorded by the assistant)
- Demonstrated on a fictional scenario only; not validated on company operations.
- Capacity and cost rates are declared assumptions, not ML predictions.
- The known estimated cost is incomplete where rates are missing (the allowance rate in the demo).
- Version 1: daily return to depot, whole-day resource reservation, no handovers, no overnight stays,
  no job splitting.
- Commit message written without a Claude co-author trailer, per the student's instruction.
- Committed as `4582e3a` (34 files, scoped `--only` commit; recorded message verified to contain no
  co-author trailer) and pushed to `origin/main`.

---

## 2026-11-27 - Session 7: milestone 5, CP-SAT optimizer and baseline comparison

### Student input
- Specified the milestone: an OR-Tools CP-SAT optimizer under the same operating rules as the rule
  baseline; a lexicographic objective (jobs, then absolute preferred-window days, then travel); honest
  solver-status handling; fictional comparison scenarios defined before evaluation; a comparison view
  and script; tests and documentation. No staging, commit or push.

### AI work (uncommitted, awaiting student review)
- Inspected the repository (tests before changes: 181 passed).
- Environment: checked compatibility first (Streamlit accepts protobuf `>=5.26.1,<8`) and saved a
  pip-freeze snapshot. Then installed `ortools==9.15.6755` into the project virtual environment, which
  added absl-py and immutabledict and downgraded protobuf from 7.36.2 to 6.33.6. `pip check` is clean.
  Read the CP-SAT documentation (statuses, `add_circuit`, `num_workers` / `random_seed`).
- Wrote `scheduling/optimizer.py` and `scheduling/comparison.py`, a `summarize_result` refactor in
  `outputs.py`, a known-zero cost for empty schedules in `costs.py`, `scripts/compare_schedulers.py`,
  a comparison section in `app/scheduling_view.py`, six fictional scenarios with their generator and a
  pre-evaluation README, two test files, and documentation.
- Results: every optimizer stage was OPTIMAL in all seven scenarios, and every itinerary passed the
  checker. One recorded scenario expectation (c3) did not match the observed result; it is reported,
  and the scenario was left unchanged.
- Corrections during development: two test doubles that used an unsolved CP-SAT solver object.

### AI decisions (pending student review)
| # | Decision | Alternatives considered |
| --- | --- | --- |
| D32 | Exact CP-SAT model: one circuit per available team-day, with no candidate-route generation. | Enumerating candidate routes (risks a restricted optimum). |
| D33 | Integer seconds with durations rounded up; results rebuilt with the baseline's exact minute timeline and checked. | Integer minutes (coarser); floating-point timing (unsupported by CP-SAT). |
| D34 | Three sequential solves, each fixing the previous objective (or bounding it, when that stage is only feasible). | A weighted single objective with large constants. |
| D35 | The total time budget is split evenly across the remaining stages; seed 42 and 1 worker by default. | Separate per-stage budgets. |
| D36 | Unscheduled jobs get either structural reasons or NOT_SELECTED_BY_OPTIMIZER, stating whether a solo route fits. | Reusing the baseline's greedy reason codes (inaccurate for an optimizer). |
| D37 | Fallback off by default; when enabled it is explicitly labelled `rule_baseline_fallback`. | Silent fallback. |
| D38 | Optional dependency extra `optimizer = ["ortools>=9.15,<9.16"]`; optimizer tests skip when OR-Tools is absent. | A hard dependency for every user. |
| D39 | An empty schedule has a known cost of 0, not an unknown cost. | Leaving it unknown. |

### AI verification (performed by the assistant, not the student)
- Test suite after changes: 207 passed. With OR-Tools simulated as absent: 181 passed, 2 modules skipped.
- Headless app check of the comparison section: it solves only when the button is pressed, and stale
  results are hidden after the scenario or settings change.

### Focused review requested by the student (2026-11-27)
- The student asked about time rounding and comparison validity, the shared solver budget and incumbent
  handling, result wording (including the c3 cost wording), the environment, and the file count. No new
  features.
- Findings (assistant):
  - The integer-second conversion changes 0 of 280 audited durations across the seven scenarios.
  - With its assignments and visit orders fixed as hard constraints (not hints), the baseline's solution
    is feasible in the optimizer's integer model in all seven scenarios. The optimizer's objective is
    lexicographically no worse in each.
  - `--time-limit` is one shared budget per scenario, split across the remaining stages.
  - A later-stage UNKNOWN keeps the previous incumbent (existing test).
  - Validated empty schedule, no solution and labelled fallback are distinct (existing tests).
- Changes (assistant):
  - Added `scheduling/equivalence.py` (rounding audit and baseline-in-model check) and
    `tests/test_scheduling_equivalence.py`, including a fractional-duration boundary regression showing
    that rounding is conservative and can accumulate.
  - The comparison script now reports the audit, the check and the solver times.
  - Documentation corrected: rounding accumulates; the "no worse" claim is now conditional on
    baseline feasibility and consistent measures; the c3 cost wording (+71%, not double); same-set and
    different-set results in separate tables; no success-rate interpretation; the reproducible install
    constraint.
- Correction: the assistant earlier reported "12 modified, 67 new" files. The actual working tree had
  11 modified and 68 new before this review.
- Test suite after these changes: 216 passed, 0 failed, 0 skipped. `pip check` clean; no dependency
  changes in this review.

### Student actions
- 2026-11-27: the student reported completing a **manual browser check** of private mode and the
  optimizer comparison section (stated by the student; not observed by the assistant). The date was
  missing from the approval message and was supplied by the student afterwards.
- 2026-11-27: the student **approved committing and pushing** this milestone, limited to the 81 listed
  files (11 modified, 70 new) (stated by the student).
- Not stated by the student: review of the optimizer code, or approval of decisions D32-D39 as a whole.

### Limitations at commit (as recorded by the assistant)
- Fictional scenarios only; not validated on company operations; no company-level improvement claimed.
- Integer-second rounding is conservative and can exclude schedules that fit exactly at a time limit
  (none of the current scenarios is affected).
- Version 1 rules: no overnight stays, multi-day jobs, handovers or job splitting.
- Commit message written without a Claude co-author trailer, per the student's instruction.

---

## 2026-11-30 - Session 8: text-only fix to stale dashboard wording

### Student input
- The student pointed out stale wording in the dashboard, prompted by external review feedback, and
  supplied the replacement text: the Overview paragraph still described only data readiness; the Project
  Status page said there was no optimised scheduler; the milestone label still read "awaiting student
  review" and could be confused with the assessed milestone.

### AI work
- Changed the wording only, in `app/app.py` (Overview paragraph, Overview caption label "Milestone:" ->
  "Status:", Project Status sentence) and `src/agriflight/services/project_status.py` (`MILESTONE` now
  reads "Development stage 5 ... (v0.5.0; commit approved by the student on 27 November 2026). Assessed
  submission: Technical Checkpoint (Milestone 2)"). No logic changes.
- Checked that no test asserts the old wording. Test suite after the change: 216 passed.

### Student actions
- 2026-11-30: the student **approved committing and pushing** this fix, limited to `app/app.py`,
  `src/agriflight/services/project_status.py` and this log (stated by the student).
- Not stated by the student: a code review.

---

## 2026-12-14 - Session 9: utilisation, weather flyability and plan-vs-actual package

### Student input
- After the checkpoint, the student and the AI assistant built a private drone-utilisation analysis
  workbook in chat (1 December 2026, versions v1-v7) from the Site Visit Planner tracker, monthly drone
  schedules and 2026 daily weather files for 103 farm divisions. The student supplied the business
  facts: three drones, an estimated 500 ha per drone-day, about 70 ha flown per hour.
- The student asked for this work to be brought into the repository to show progress.

### AI work
- Wrote `src/agriflight/utilisation/` (weather, fleet, slippage), `scripts/run_utilisation.py`,
  `examples/utilisation/assumptions_example.json`, `docs/utilisation_analysis.md`, three test modules
  and a fictional fixture module. Logic follows the workbook formulas, except that missing weather is
  reported as unknown rather than treated as 0 mm (documented).
- One defect found while testing (a nullable-boolean aggregation error) and fixed. A first real-data
  run matched no weather to slip records because the workbook names weather locations by file stem;
  added an explicit `weather_key` option and reran.
- Ran the script on the private records; outputs stayed in `..\Analysis_Private\utilisation_v0_1`.
  Monthly utilisation and plan-vs-actual counts reconcile exactly with the workbook.
- Test suite in the Linux VM: 211 passed, 4 skipped (Streamlit/OR-Tools not installed there).
- Review in the Windows project environment (Claude Code, 14 December 2026): full suite 253 passed,
  0 failed, 0 skipped, with 6 pandas deprecation warnings (`Series.dt.dayofweek`) from the new package.
  `openpyxl`, which the script needs to read the workbook, is not installed in this environment and
  not declared in `pyproject.toml`; the real-data run was therefore not repeated here.

### Student actions
- 2026-12-14: the student **approved committing and pushing** this stage, limited to the 13
  listed files (the student replied "ok" to the approval request covering both stage-6 commits).
- Not stated by the student: a code review.

---

## 2026-12-14 - Session 10: anonymised shareable dataset (Claude Code)

### Student input and decision
- **Decision (stated by the student, 14 December 2026):** the student approved publishing an anonymised
  derivative of the operational data in the repository. This changes the earlier rule that only the
  synthetic demo CSV is publishable. It is recorded in `CLAUDE.md`.
- The student specified the files, the coding scheme (farm letters by first flight date, W/P/D codes),
  1-decimal coordinates, vehicle-suitability evidence, a draft label for the schedule, the key location
  outside the repository, a privacy scan, reproduction targets and an October/November data check.
- The assistant pointed out that a full pairwise distance matrix computed from exact coordinates would
  let exact positions be reconstructed. The student chose coarse rounding (5 km / 0.25 h) and publishing
  only base-to-farm and same-group pairs (options b and c).

### AI work
- Installed `openpyxl 3.1.5` in the project environment (`pip check` clean) and declared an optional
  `utilisation` extra in `pyproject.toml`.
- Reran the private analysis on Windows into `..\Analysis_Private\utilisation_v0_1_windows_recheck`
  (the 14 December outputs were not overwritten). It gave 827 flights, 17.8% fleet utilisation and
  0.54 drones needed per working day. On-plan rates were 67.5% for the plan source and 53.6% for the
  tracker source.
- Wrote `src/agriflight/shareable.py` (coding, rounding, distance and redaction rules),
  `scripts/build_shareable_dataset.py`, `data/shareable/README.md` and the seven CSV files, plus
  `tests/test_shareable_builder.py` (fictional workbook and weather fixtures).
- Added a `--shareable-dir` mode to `scripts/run_utilisation.py`. Split `read_weather_csv` /
  `load_weather_dir` into `parse_weather` and `combine_weather`; their behaviour is unchanged.
- Added a narrow `.gitignore` exception: CSV files and the README in `data/shareable/` only.
- Defects found and fixed before any commit:
  - the base-town name appeared in a free-text trip reason (now redacted to `BASE`);
  - "Not placed this month" schedule rows were misread as placed;
  - `days_vs_due` was written as a float.
- Not done: vehicle suitability. The workbook farms can be linked to the integrated dataset's vehicle
  evidence only through its restricted identity key, which was not loaded. Matching on area and dates
  would work, but it would re-identify farms, so it was not done. Every farm is `unknown`.

### AI verification (performed by the assistant, not the student)
- **Reproduction from `data/shareable/` alone** (`..\Analysis_Private\utilisation_shareable_check`):
  - Monthly utilisation, period totals, monthly flyable days and the status-by-reason counts for both
    plan sources are identical to the private run.
  - The drone-day log is identical after mapping serials to codes.
  - The daily flyable share differs on 188 of 334 days. The private run includes 7 weather files for
    farms not yet flown, which are excluded from the shareable data. The fleet-flyable classification
    is identical on every day.
- **October/November check:** both months total 6,752.71 ha from 92 flights. The same 92 farms were
  each flown exactly once in both months, and every flight carries its farm's fixed image-processing
  area. Dates, drones and sources differ (gaps of 19-46 days, median 29; 14 November flights come from
  the image-processing log). The month was not copied. The identical totals follow from the area
  definition. This is documented in the dataset README; the data was not changed.
- **Privacy scan** (local script, not committed):
  - Name list: 450 names from every name column of the workbook, its farm-mapping sheet, all 103
    weather-file names and their division column, plus the company name, the base town and the drone
    serial prefix. These gave 208 word fragments of 4 or more letters, plus 11 short upper-case IDs.
  - Scanned all 27 new or changed files, case-insensitive, matching whole words.
  - Real-name hits: 0. The 53 word hits were all ordinary English words from column headers and notes,
    each reviewed.
  - Short-ID hits: only "PDF". Coordinates have at most 1 decimal place.
  - Positive control: the same scan found 134 of the 208 fragments in the private key files.
- Tests: see `docs/technical_checkpoint.md`.

### Student actions
- 2026-12-14: decision to publish an anonymised derivative (stated by the student).
- 2026-12-14: the student **approved committing and pushing** this dataset as a second commit, limited
  to the 19 listed files (the student replied "ok" to the approval request).
- Not stated by the student: a code review, or a check of the published CSV files.
- Correction: the assistant first described the step-2 commit as 14 files. It is 19: 11 new, 5
  modified, and 3 step-1 files that step 2 changed.

---

## 2026-12-14 - Session 11: development stage 7, late-flight prediction (Claude Code)

### Student input
- The student specified the task in full:
  - the target (completed after the planned date), the feature list and no leakage;
  - separate plan and tracker sources;
  - a 70/30 time split with TimeSeriesSplit tuning;
  - models B0, B1, M1 and M2 with `random_state=42` and small grids;
  - the metrics, a threshold chosen on training folds, a bootstrap CI and permutation importance;
  - outputs in `reports/`, a pinned `ml` extra, tests, the `dayofweek` fix and documentation.

### AI work
- Installed `scikit-learn 1.10.0` in the project environment (with numpy 2.5.5, scipy 1.18.1, joblib
  1.6.0 and threadpoolctl 3.8.0); `pip check` is clean. Added the optional extra
  `ml = ["scikit-learn==1.10.0"]`.
- Wrote `src/agriflight/prediction/` (`features.py`, `evaluate.py`), `scripts/run_prediction.py`,
  `tests/test_prediction.py` (fictional fixtures) and `docs/late_flight_prediction.md`.
- Replaced `dt.dayofweek` with `dt.day_of_week` in `utilisation/fleet.py` and `utilisation/weather.py`.
- Choices beyond the specification:
  - A **date-level bootstrap** interval, reported alongside the requested row-level one, because
    flights on the same day are not independent.
  - The **best model** is chosen on training-CV PR-AUC, not on the test set.
  - The logistic regression grid is written as `alpha` = 1/C, because scikit-learn 1.10 deprecates
    `C`. The models are the same as C ∈ {0.01, 0.1, 1, 10}.
- Reported results:
  - **Plan source:** M2 and M1 beat B1, also under the date-level interval, mostly through one farm
    group, not weather. M2's training-chosen threshold flags every flight late.
  - **Tracker source:** no model beats the baselines.
- Not done: the vehicle-suitability feature is constant (unknown for every farm). A "flag the
  overnight group" baseline was not added, because it would have been defined after the results
  were seen.

### AI verification (performed by the assistant, not the student)
- Tests: 293 passed, 0 failed, 0 skipped, with no warnings.
- The leakage test moves completed dates while keeping each label and checks that every feature is
  unchanged.
- The test-isolation test flips every test label and checks that the hyperparameters, thresholds,
  CV scores and best model are unchanged.

### Student actions
- 2026-12-15: the student **approved committing and pushing** this stage, limited to the 11 listed
  files (stated by the student).
- Not stated by the student: a code review, or a check of the prediction results.

---

## 2026-12-15 - Session 12: stage 7b, target sensitivity and post-hoc checks (Claude Code)

### Student input
- The student requested five follow-ups to stage 7:
  1. rerun the evaluation with late defined as slip > 0, > 2 and > 5 days, with slip > 0 kept as the
     primary, pre-registered result;
  2. count the multi-day trip artefact in overnight groups;
  3. add the post-hoc baseline B2, "late if the farm is in an overnight group", labelled post hoc and
     not used for model selection;
  4. confirm in writing how `farm_groups.csv` was built;
  5. add a "Sensitivity and post-hoc checks" section, with the interpretation that delays are driven
     mainly by trip structure and location, not planned-date rain.
- The B2 baseline and the interpretation were proposed by the student after seeing the stage-7
  results.

### AI work
- `features.build_table` gained `late_after_days` (default 0, so the primary target is unchanged) and
  `farm_groups`. It returns four check columns (`group_code`, `slip_days`, `overnight_group`,
  `trip_days`) that are not in `FEATURES`.
- `evaluate.evaluate` adds B2 when `overnight_group` is available. It reports paired bootstrap
  differences M1 − B2 and M2 − B2, keeps B2 out of model selection, and refuses to evaluate with fewer
  than 5 late flights in training or test.
- New `prediction/checks.py` with `trip_length_artefact`. It counts a late flight as within the trip
  length when 1 ≤ slip ≤ drone_days_needed − 1, which is an upper bound.
- `run_prediction.py` runs both sources at all three thresholds and writes the sensitivity files and
  `trip_length_artefact.csv`. Added 5 tests and the doc section; updated the stage-7 interpretation and
  limitations, and the technical checkpoint.
- Grouping provenance (item 4):
  - Read in place, without copying, the private `_analysis_inputs/apply.py` and the keys of
    `plan.json`. The script only rewrote route order and distance on 7 existing group rows (and the
    draft-schedule dates and notes), so it does not show how membership was formed. No grouping code
    was found.
  - Computed co-flight agreement by month from `data/shareable/`.
  - Reported that the records neither show that grouping used completion data, nor rule out that
    flight dates (estimated positions, or calibration against recent routes including November)
    influenced it. Added this to the limitations.
- Findings reported honestly, including where they qualify the requested interpretation:
  - The primary results reproduce stage 7 exactly.
  - On the plan source, B2 reaches PR-AUC 0.641. Neither M1 nor M2 beats it with a date-level interval
    that excludes zero at slip > 0.
  - The trip-length artefact is at most 4 of 122 plan late flights (3.3%). G06's lateness is mostly
    week-scale deferral, so "trip structure" is supported as an association, not as the same-trip
    mechanism.
  - The interpretation is worded as an association.

### AI verification (performed by the assistant, not the student)
- Tests: 298 passed, 0 failed, 0 skipped (293 before, plus 5).
- The new tests check that:
  - the threshold changes only the target;
  - the check columns are not features;
  - B2 leaves tuning, thresholds, selection and the learned models' metrics unchanged;
  - the guard for too few late flights works;
  - the artefact count is correct on a hand-made table.
- The doc tables were generated from `reports/prediction/` outputs, not copied by hand.

### Student actions
- 2026-12-15: the student **approved committing and pushing** this stage, limited to the 8 listed
  files (the student replied "ok" to the approval request).
- Not stated by the student: a code review, or a check of the sensitivity results.

---

## 2026-12-15 - Session 13: stage 8 part A, schedulers on the anonymised November 2026 scenario (Claude Code)

### Student input
- The student specified the task:
  - convert `data/shareable` into the existing scenario format: the November 2026 farms, a
    planned date ± 5 days window, the travel matrix, 3 drones and 2 teams, Mon-Fri, a 10 h day and
    area/70 + 0.25 h;
  - put every assumption in `scenario.json`;
  - write the scenario to `data/shareable/scenarios/nov2026/`;
  - compare MANUAL, the rule baseline and CP-SAT with the same checker and costs, and list manual
    breaches;
  - run a 2-drone variant, add tests and write `docs/scheduling_real_month.md`, then stop for approval.
- Part B (the dashboard) waits for the student's approval of part A.

### AI work
- New `scheduling/month_scenario.py` and `scheduling/month_eval.py`, `scripts/build_november_scenario.py`,
  `scripts/evaluate_november.py`, `examples/scheduling_real_month/nov2026_assumptions.json`, and the two
  scenario folders, built by the script.
- Allowed the scenario folders in `.gitignore`.
- `contracts.format_hhmm` returns "unknown" for an unknown (NaN) time instead of raising. Unknown times
  arise after a missing leg in the recorded plan.
- Optional CP-SAT warm start (`OptimizerConfig.hint_from_baseline`, default off):
  - It passes the baseline's schedule as a solution hint, completed by solving a copy of the model with
    the baseline routes fixed, and hints every variable between stages.
  - It was added after cold-start probes failed on the 92-job model: 60 s budget, nothing found; 300 s
    with 8 workers, 44 jobs; a later 300 s run with 1 worker, 7 jobs.
  - With 8 workers the hint was not effective (35 jobs), so 1 worker is used.
  - The model and the default path are unchanged; the fictional-scenario tests still pass.
- Decisions not specified by the student, stated in the doc:
  - the window is soft (the preferred window); travel pairs are used in both directions;
  - a bundle is one crew with one drone;
  - no separate break within the 10 h day; cost rates are blank;
  - the manual stop order is reconstructed by nearest neighbour, crews are assigned in drone order,
    and unrecorded drones get a free drone;
  - CP-SAT gets a 300 s budget with seed 42 and 1 worker.
- Conflicts with CLAUDE.md, applied because the student explicitly requested them, and flagged here:
  - the ±5-day cadence window is applied to real (anonymised) records;
  - a scenario derived from real data is written inside the repository. It is derived only from the
    approved shareable dataset.
- Results reported honestly:
  - the model plans fly earlier and so keep fewer farms in the window than the manual plan (75 vs 91);
  - CP-SAT did not improve on the baseline within the budget;
  - the 2-drone variant loses no jobs, only because 2 crews bind;
  - cost is unknown.
- A mid-run fix to the breach list (two routes on the same crew and drone) does not change the
  November figures. This was confirmed by rerunning the manual scoring.

### AI verification (performed by the assistant, not the student)
- Tests: 306 passed, 0 failed, 0 skipped (298 before, plus 8 with fictional fixtures).
- Both scenarios load through the existing contract with no input warnings. Both model plans pass
  every independent check.
- Privacy scan of the changed files:
  - no real names, no short-ID hits, and coordinates have at most 1 decimal place;
  - the only matches were generic English words that also appear in the workbook's label text (for
    example "data", "team", "Group", "Note").

### Student actions
- 2026-12-15: the student **approved committing and pushing** part A, limited to the 33 listed files
  (the student replied "ok" to the approval request).
- Not stated by the student: a code review, or a check of the comparison results.

## 2026-12-15 - Session 14: stage 8a, fair November comparison (Claude Code)

### Student request
- Make the November comparison fair before the dashboard (part B still waits):
  - window START hard (no job before planned date − 5 days), window END soft (lateness penalised and
    reported), for the baseline, CP-SAT and the scoring of the manual plan;
  - a FULL farm × farm (+ BASE) road matrix from the exact private coordinates (haversine × 1.22,
    53 km/h), km rounded to 5, hours from the rounded km. The student decided that a full matrix may be
    published, with rounding as the mitigation against approximate position reconstruction;
  - a weekly (Mon-Fri) rolling-horizon CP-SAT option, 60 s per week, warm-started from that week's
    baseline, carrying unscheduled and late jobs forward and fixing earlier weeks;
  - rerun MANUAL vs baseline vs CP-SAT (month and weekly) for 2 crews × 3 drones and 2 × 2, plus a
    3-crew sensitivity row;
  - update CLAUDE.md (shareable scenarios may be committed; ±5 days is an approved planning assumption
    for the anonymised records), the scheduling docs and this log.

### AI work (Claude Code, Claude Opus 5.5)
- `shareable.full_travel_rows` and `hours_from_km`; the builder now writes the full matrix (4,278
  pairs: 92 base-to-farm, 295 same-group, 3,891 other farm pairs; 29 pairs round to 0 km). The private
  sources were read in place; the key stayed outside the repository. Only `travel_matrix.csv` changed.
- `month_scenario`: new required assumption `window_start_hard`; when true, the window start is written
  as `hard_earliest_date`. The 3-crew variant `nov2026_3teams` is built by the same script.
- `month_eval`: new metrics (jobs before window start, late jobs, lateness days) and a
  `before_window_start` breach.
- `scheduling.rolling.optimize_weekly` (new) and an `OptimizerConfig.presolve` switch (default on).
- `evaluate_november.py` rewritten for three fleets; the whole-month solve runs in a child process with
  a wall-clock cap; the cold-start run was dropped as requested.
- Problems found and reported, not hidden:
  - the full matrix makes the CP-SAT model dense (about 0.8 million arc variables for the month; 1.2
    million with 3 crews). A first full run returned no CP-SAT schedule at all: presolve took about 43 s
    on one week before the warm-start hint was loaded. Presolve was then switched off for this
    evaluation (a solver setting, not a model change), and the run repeated;
  - every CP-SAT plan returned is identical to the rule baseline; travel (stage 3) was not improved and
    not proven optimal; the 3-crew whole-month solve found no solution;
  - 17 November has three flights by drones D1, D2 and one not recorded, not three recorded drones.
- Decisions not specified by the student, stated in the docs: a week is offered only jobs whose hard
  dates allow one of its days; presolve off for the evaluation; a 1,200 s wall-clock cap on the
  whole-month solve; the 3-crew scenario id suffix.

### AI verification (performed by the assistant, not the student)
- Tests on the committed state plus only this change set (a scratch copy of HEAD with these files):
  311 passed, 0 failed, 0 skipped (306 before, plus 5 test functions with fictional fixtures; builder
  assertions updated for the full matrix). In the working tree, together with the uncommitted part B
  files, 315 passed (one run took 26 min 47 s with other processes running; a repeat took 2 min 7 s).
- Stage 6 utilisation (plan and tracker sources) and stage 7 prediction outputs are byte-identical
  before and after the rebuild. Neither reads `travel_matrix.csv`; prediction uses `farms.csv` base
  distances, which did not change.
- All three scenarios load through the contract with 92 jobs and no input warnings; every model plan
  passes every independent check; the itineraries were compared job by job with the baseline.
- Privacy scan of the changed files: no real names, no short-ID hits (only "PDF", already in the
  README), coordinates with at most 1 decimal place; the token matches are common English words in
  labels and code (for example "data", "farm", and "factory" from Python's `default_factory`).

### Student actions
- 2026-12-15: the student **approved committing and pushing** stage 8a, limited to the 35 listed files
  (the student replied "ok" to the approval request).
- Not stated by the student: a code review, or a check of the comparison results.

## 2026-12-15 - Session 15: stage 8 part B and stage 8b, "Fleet & weather" dashboard tab (Claude Code)

### Student input
- After approving part A, the student asked for (part B):
  - a "Fleet & weather" tab reading `data/shareable`, showing monthly utilisation and flyable days,
    plan-vs-actual status and reasons, the prediction results (from `reports/prediction`, or a message)
    and the November comparison;
  - logic in `src/agriflight`, with `app.py` presentation only;
  - a smoke test, and `project_status` updated to "Development stage 8".
- Part B was then held back while stage 8a changed the November comparison (Session 14). Stage 8b
  asked to finish it against the 8a results:
  - recorded plan vs rule baseline vs CP-SAT month vs CP-SAT weekly for 2×3, 2×2 and 3×3, with jobs
    before window start, jobs in window, late jobs and days, drone-days, road km, travel hours and
    breaches;
  - state that CP-SAT returned the baseline's plan, and that the travel comparison is not
    like-for-like (the recorded plan includes long, probably overnight days);
  - `project_status`: stage 8 complete; window start HARD, end soft; no optimisation advantage or
    saving claimed;
  - full suite and a headless app run, tabs for a manual browser check, then the proposed commit and
    a wait for approval.

### AI work (Claude Code, Claude Opus 5.5)
- Part B (written before stage 8a, not committed then):
  - new `services/fleet_weather.py`, using the existing utilisation functions. `read_shareable` moved
    there from `scripts/run_utilisation.py`, which now imports it; its output was checked unchanged
    (827 flights, 17.8%, 67.5%);
  - new `app/fleet_weather_view.py`; the tab is added in `app/app.py`. Optional environment
    overrides (`AGRIFLIGHT_SHAREABLE_DIR`, `AGRIFLIGHT_REPORTS_DIR`) let the tests use fictional files;
  - result tables are read from `reports/`, not recomputed (the November evaluation takes about 30
    minutes);
  - the `app.py` Overview paragraph and several `project_status` lines were reworded, beyond the
    requested label, so the dashboard no longer says that no model was trained or that scheduling is
    fictional-only.
- Stage 8b:
  - `november_view` parses the stage-8a `comparison.csv` (metrics as rows, `plan [scenario]`
    columns) into one row per fleet and plan, with readable breach labels. A file in another layout is
    refused with an error, which the tab shows as a warning, rather than guessed;
  - `cp_sat_matches_baseline` compares the saved itineraries job by job (day, crew-drone pair, stop).
    The tab's statement that CP-SAT returned the baseline's plan is generated from this check, not
    hard-coded; `november_notes` builds the other statements (plans with no schedule, the travel
    caveat with the number of long recorded days, no claimed advantage);
  - `project_status`: "Development stage 8 complete"; the cadence line says ±5 days is an approved
    planning assumption for the anonymised records only, with the start HARD and the end soft; no
    optimisation advantage or saving claimed. Measured results were kept out of this module, as its
    docstring requires; the tab shows them.
- Tests: `tests/test_fleet_weather.py` (fictional comparison file and itineraries, including a case
  where CP-SAT differs and one where the itineraries are missing, and an old-layout file);
  `tests/test_app_smoke.py` expects the new tab and the new status text and points the tab at empty
  folders.
- Followed the bundled Streamlit guidance: native elements, `alt=` on charts and tables, no CSS,
  cached data loading, agent-API check of the running app.

### AI verification (performed by the assistant, not the student)
- Tests: 319 passed, 0 failed, 0 skipped (311 at commit 573df6d, plus 8 with fictional fixtures).
- Ran the app headless (localhost, agent API) on the real shareable data and the stage-8a reports:
  - six tabs; no exception; the Fleet & weather tab showed 17.8% utilisation, 0.54 drones per
    working day and 67.5% / 53.6% on plan;
  - the November table had 11 rows (4 plans × 2×3, 3 × 2×2, 4 × 3×3) matching
    `docs/scheduling_real_month.md`, and the note "CP-SAT returned the rule baseline's plan in 5 of the
    5 cases where it found one";
  - switching the plan-source control worked; the server console showed no warnings or errors.
- This is not a browser check. No type checker is configured in the project, so none was run.

### Student actions
- 2026-12-15: the student stated that they **did a manual browser check** of the app ("browser check
  done on 15 Dec 2026"); the tabs or details checked were not stated.
- 2026-12-15: the student **approved committing and pushing** part B and 8b, limited to the 9 listed
  files (the student replied "ok" to the approval request).
- Not stated by the student: a code review.
- Added later on 15 December 2026, as stated by the student in the stage 9 request: the browser check
  covered **all six tabs** (Overview, Data Explorer, Data Quality, Scheduling baseline, Fleet & weather,
  Project Status) with the expected headline values, as recorded in the student's check document of
  15 December 2026 (kept outside the repository; not seen by the AI assistant).

## 2026-12-15 - Session 16: stage 9, reproducibility and release v1.0.0 (Claude Code)

### Student input
- Stage 9 request:
  - a pinned `requirements.txt` from the working `.venv` (`pip freeze`, the editable package excluded),
    with a header naming Windows 11 and Python 3.14.7; `pyproject.toml` extras unchanged; `pip check`;
  - `docs/reproducibility.md`: OS, Python and package versions read from the environment, hardware,
    every seed and solver setting, exact commands with expected run times and headline numbers, and
    data availability;
  - a fresh-clone test in a new folder outside the repository: new venv, install from
    `requirements.txt` plus `pip install -e ".[app,dev,optimizer,ml]"`, the full suite,
    `run_utilisation` and `run_prediction` from `data/shareable`, numbers compared with the docs;
    `evaluate_november` only if it takes 30 minutes or less;
  - version 1.0.0 in `pyproject.toml`, `agriflight.__init__` and `project_status`; README updated;
    stale "v0.5.0" wording removed from user-visible text;
  - the Session 15 browser-check details added (recorded above under Session 15).
- Hardware supplied by the student: AMD Ryzen 7 7435HS (3.10 GHz), 32 GB RAM (4800 MT/s), Windows 11
  Home 26H2 (OS build 26300.9974), 64-bit; NVIDIA RTX 4060 Laptop GPU (8 GB) present but not used.

### AI work (Claude Code, Claude Opus 5.5)
- `requirements.txt`: `pip freeze --exclude-editable` of the development `.venv` (49 packages) under a
  comment header. `pip check` in that environment: "No broken requirements found."
- `docs/reproducibility.md`: package versions read with `pip freeze` and `platform`. Seeds and settings
  read from the code (`prediction/evaluate.py`, `scheduling/optimizer.py`) and from the saved
  `run_metadata.json` files. That showed the published November run used `--month-cap 1200`, while the
  script default is 1800; the guide gives the exact command. Expected numbers were read from the script
  output and from the saved result files, and checked against `comparison.csv` and `summary.csv`.
- Version 1.0.0 in `pyproject.toml` (the description reworded too; extras unchanged),
  `agriflight.__version__` (the package docstring, which said the package had no model and no
  scheduler, was corrected) and the `project_status` milestone. One `IMPLEMENTED` line was added for
  stage 9.
- README rewritten for v1.0.0. `docs/architecture.md` was retitled v1.0.0 and given a section for the
  stage 6-8 components. In `docs/technical_checkpoint.md`, the current version, the summary paragraph,
  the Session 15 browser-check row and a stage 9 section were updated. Historical "v0.5.0" mentions
  (the milestone table, earlier sections, this log) were kept as records.
- New `tests/test_release.py` (2 tests): one version in `pyproject.toml`, `__version__` and the status
  text; `requirements.txt` holds only exact pins and does not pin the project itself.

### AI verification (performed by the assistant, not the student)
- Tests in the working repository: 321 passed, 0 failed, 0 skipped (319 before, plus 2 new).
- Fresh clone: commit 334e9c6 was cloned from GitHub into a new folder outside the repository. This
  release's changes were applied there as a patch and the new files copied in. A new venv (Python
  3.14.7) was set up with `pip install -r requirements.txt` and `pip install -e ".[app,dev,optimizer,ml]"`;
  pip used its local wheel cache. `pip check` was clean.
  - full suite: 321 passed (1 min 36 s);
  - `run_utilisation.py` (tracker and plan): 827 flights, 17.8%, 0.54, 53.6% / 67.5%; all output files
    identical to the working-repository run, cell for cell;
  - `run_prediction.py` (4 min 28 s): every result CSV identical to the published `reports/prediction/`;
  - `evaluate_november.py`, published command. It took **36 min 20 s**, over the student's 30-minute
    limit. The assistant had estimated about 23 minutes from the saved run metadata and started the run
    on that estimate; this is reported here as a deviation. Every row matched except **CP-SAT weekly,
    2 crews × 2 drones**: a time-limited week-1 solve scheduled 48 jobs instead of 47, giving a
    different valid plan with 23 drone-days and 4,520 km / 85.28 h against 22 and 4,330 / 81.69. It had
    92 of 92 jobs in window, 0 late and passed all checker tests. In that run CP-SAT matched the
    baseline in 4 of 5 cases, not 5 of 5. Month-run times also differed (737 s and 702 s against 332 s
    and 299 s). The difference is documented in `docs/reproducibility.md`. The published results in
    `docs/scheduling_real_month.md` were not changed; at the student's request a one-line rerun note was
  added there (below).
- Privacy scan of the 11 changed files: no real names or name fragments; only generic words (for example "PDF", "Group", "Note"); coordinates at 1 decimal place at most.
- No browser check by the assistant. No type checker is configured in the project.

### Student actions
- 2026-12-16: the student asked for a one-line rerun note in `docs/scheduling_real_month.md` (the
  CP-SAT weekly 2×2 difference) and for that file to be included in the commit.
- 2026-12-16: the student **approved committing and pushing** stage 9, limited to the 11 listed files,
  and **approved creating and pushing the annotated tag v1.0.0** (stated by the student).
- Not stated by the student: a code review, or a check of the fresh-clone results.
