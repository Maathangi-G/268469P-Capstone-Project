"""Rolling-horizon CP-SAT: solve the month one Mon-Fri week at a time.

Student request (stage 8a, 15 December 2026). Each week:

* the jobs offered are those not yet scheduled whose hard dates allow at least
  one day of that week (jobs whose window has not opened yet wait; jobs whose
  window has ended carry forward as soft-late jobs);
* CP-SAT (``optimize``) runs on a sub-scenario with that week's days and those
  jobs, with the same three lexicographic stages, warm-started from the rule
  baseline built for the same sub-scenario;
* the routes it returns are fixed: later weeks never change them.

The combined plan is a normal ``ScheduleResult`` on the full scenario, so the
shared checker and metrics apply to it unchanged. The status of every stage of
every week is reported; a week without a solver solution schedules nothing
(no silent fallback).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field, replace
from datetime import date

from agriflight.scheduling.contracts import Scenario
from agriflight.scheduling.optimizer import OptimizerConfig, OptimizerOutcome, optimize
from agriflight.scheduling.rule_baseline import ScheduleResult, date_allowed


@dataclass
class WeeklyOutcome:
    result: ScheduleResult
    weeks: list[dict] = field(default_factory=list)
    runtime_s: float = 0.0
    status_label: str = ""


def working_weeks(horizon: list[date]) -> list[list[date]]:
    """Horizon Mon-Fri days grouped by ISO week, in date order; weeks with no weekday are dropped."""
    weeks: dict[tuple[int, int], list[date]] = {}
    for d in sorted(horizon):
        if d.weekday() < 5:
            weeks.setdefault(d.isocalendar()[:2], []).append(d)
    return list(weeks.values())


def optimize_weekly(scenario: Scenario, config: OptimizerConfig | None = None) -> WeeklyOutcome:
    """Week-by-week CP-SAT; ``config.time_limit_s`` is the budget PER WEEK."""
    cfg = config or OptimizerConfig(time_limit_s=60.0, hint_from_baseline=True)
    t0 = time.perf_counter()
    routes, assignments, status, explained = [], {}, [], {}
    weeks = []
    for week in working_weeks(scenario.horizon):
        offered = {j: job for j, job in scenario.jobs.items()
                   if j not in assignments and any(date_allowed(job, d) for d in week)}
        row = {"week": f"{week[0]} to {week[-1]}", "jobs_offered": len(offered), "jobs_scheduled": 0,
               "status_label": "", "stages": "", "runtime_s": 0.0, "warm_start": ""}
        if not offered:
            row["status_label"] = "no jobs offered"
            weeks.append(row)
            continue
        sub = replace(scenario, horizon=list(week), jobs=offered)
        out: OptimizerOutcome = optimize(sub, cfg)
        row.update(status_label=out.status_label, runtime_s=out.runtime_s,
                   warm_start=out.model_size.get("warm_start", ""),
                   stages="; ".join(f"{s['stage']} {s['status']}" for s in out.stages))
        if out.result is not None and out.method == "cp_sat_optimizer":
            routes.extend(out.result.routes)
            assignments.update(out.result.assignments)
            status.extend(out.result.bundle_day_status)
            for u in out.result.unassigned:
                explained[u["job_id"]] = u
            row["jobs_scheduled"] = len(out.result.assignments)
        else:
            row["stages"] += f" -> nothing scheduled this week ({out.message.strip()})"
        weeks.append(row)
    unassigned = []
    for j in sorted(set(scenario.jobs) - set(assignments)):
        last = explained.get(j)
        if last is None:
            last = {"job_id": j, "division_id": scenario.jobs[j].division_id,
                    "status": "not scheduled by the weekly optimizer",
                    "reason_codes": "NOT_OFFERED_IN_ANY_WEEK", "detail": "no week had an allowed day for this job"}
        unassigned.append({**last, "detail": "last week offered: " + last["detail"]})
    labels = {w["status_label"] for w in weeks if w["status_label"] != "no jobs offered"}
    result = ScheduleResult(scenario, sorted(routes, key=lambda r: (r.day, r.bundle_id)), assignments,
                            unassigned, status)
    return WeeklyOutcome(result, weeks, round(time.perf_counter() - t0, 4),
                         "/".join(sorted(labels)) or "no weeks solved")
