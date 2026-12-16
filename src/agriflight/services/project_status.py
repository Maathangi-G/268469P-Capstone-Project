"""Static, reviewable statement of milestone status shown in the dashboard.

Kept as data (not UI code) so it is versioned and easy to update honestly.
Nothing here is a measured result.
"""

from __future__ import annotations

MILESTONE = (
    "Development stage 8 complete - fleet and weather dashboard, late-flight prediction and a fair "
    "scheduler evaluation on the anonymised shareable dataset (release v1.0.0). "
    "Assessed submission: Technical Checkpoint (Milestone 2)"
)

SUMMARY = (
    "Late-flight classifiers were trained and evaluated on the anonymised shareable dataset only "
    "(no model on the private integrated package). The rule-based baseline and the CP-SAT optimizer "
    "produce draft schedules on fictional scenarios and on the anonymised November 2026 scenario; "
    "they are not dispatch authorisation. No optimisation advantage or saving is claimed (results: "
    "Fleet & weather tab and docs/scheduling_real_month.md)."
)

CADENCE_POLICY = {
    "target_interval_days": 30,
    "operational_tolerance_days": 5,
    "proposal_tolerance_days": 3,
    "status": ("For the anonymised records only, +/-5 days around the plan-source planned date is an approved "
               "planning assumption (student decision, 15 December 2026): the window START is HARD (no flight "
               "before planned date - 5 days) and the window END is soft (lateness penalised and reported). "
               "Not applied to the private integrated dataset; not confirmed as a contractual service rule."),
    "note": (
        "Operational instruction (student): 30 days +/-5. Submitted proposal (p.1 and p.2 section 3.3): "
        "about 30 days after the previous completed flight, approximately +/-3 days. These are kept "
        "separate and not reconciled. Which service periods apply, the cadence anchor and how multi-day "
        "captures count as a completed service are unconfirmed."
    ),
}

IMPLEMENTED = [
    "Synthetic demonstration dataset (data/sample/demo_operations.csv) with documented intentional quality issues.",
    "CSV loader, validator and summaries for the synthetic demonstration schema.",
    "Explicit data modes: synthetic (default) and private operational dataset via AGRIFLIGHT_DATA_DIR.",
    "Read-only loader for 18 integrated-package tables: text-preserving, strict date/boolean/number parsing.",
    "Application checks: required columns, primary keys, foreign keys, hierarchy, snapshot reconciliation.",
    "Descriptive views: divisions/readiness, source observations by layer, budget and vehicle evidence, data quality.",
    "Budget safeguards: one row per fuel trip, no cost allocation to linked farms, rollups kept separate.",
    "Automated tests with fictional relational fixtures (no real rows).",
    "Reproducible EDA: completeness, recorded-date history, gaps between recorded capture dates, area evidence, overlap.",
    "Coverage-target feasibility report and feature-availability review (results private).",
    "Historical-mean baseline: implemented and tested; not fitted or evaluated on operational targets.",
    "Rule-based scheduling baseline: draft itineraries, estimated costs and an independent checker "
    "(not optimisation, not dispatch authorisation).",
    "OR-Tools CP-SAT optimizer under the same rules (lexicographic: jobs, preferred-window days, travel) "
    "and a reproducible baseline comparison on seven fictional scenarios.",
    "Anonymised shareable dataset (data/shareable/): codes only, rounded coordinates and distances.",
    "Fleet utilisation, weather flyability and plan-vs-actual analysis (stage 6).",
    "Late-flight prediction with a time-ordered split, baselines, sensitivity and post-hoc checks (stage 7).",
    "Scheduler evaluation on the anonymised November 2026 scenario against the recorded month: hard window "
    "start, full rounded travel matrix, whole-month and weekly CP-SAT, 2x3, 2x2 and 3x3 fleets (stage 8).",
    "Fleet & weather dashboard tab presenting the stage 6-8 results (stage 8).",
    "Pinned requirements.txt and a reproducibility guide (docs/reproducibility.md) with commands, seeds, "
    "solver settings and expected headline numbers (stage 9).",
]

PENDING = [
    "Approved completion rule and completed-service ledger (input contract empty).",
    "Verified daily-hectare targets: coverage-model training is blocked until they exist.",
    "Cadence-window evaluation on approved service records.",
    "Fitting/evaluating the baseline and ML models (proposal section 3.2) on verified targets.",
    "Approved real planning scenario (due dates, resources, availability, depots, travel matrix, rates).",
    "Comparison on an approved real planning scenario (November 2026 uses anonymised records and student "
    "planning assumptions, not approved company inputs; no cost rates).",
    "Overnight stays and multi-day jobs (supported by neither the baseline nor the optimizer yet).",
    "Weather-informed replanning, scenario and cost analysis (proposal sections 3.4-3.6).",
]

OPEN_DECISIONS = [
    ("Completion rule", "How multi-day captures and partial coverage count as one completed service (currently unknown)."),
    ("Cadence tolerance", "Operational +/-5 days vs proposal +/-3 days - which applies for evaluation."),
    ("Cadence anchor", "Proposal: previous completed service; no verified completion dates exist yet."),
    ("Service periods", "Which divisions/periods are recurring service; onboarding dates are unknown."),
    ("Source precedence", "How overlapping main_monthly, older_archive and annual_cycles records are reconciled."),
    ("Mappings", "Approval of unresolved operation-unit to division links and route-entity candidates."),
    ("Resources and locations", "Pilot availability, physical vehicles, base location and verified access points."),
]

NOT_CLAIMED = [
    "No model has been trained on the private integrated package; late-flight results use the shareable data only.",
    "No completed services, overdue or cancellation labels have been derived. 'Late' in stage 7 means completed "
    "after the planned date in the shareable plan records, not a missed service.",
    "No scheduling improvement, optimisation advantage, travel saving or cost saving is claimed.",
    "Scheduling outputs are drafts; no company division is made scheduler-ready.",
    "Optimizer-vs-baseline differences on fictional scenarios are not company-level improvements.",
    "Source observations are not treated as completed flights or reconciled services.",
    "Budget rows are historical estimates, not actual spend or a forecast budget.",
]
