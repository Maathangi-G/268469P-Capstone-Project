"""Score a recorded (manual) month and compare it with the schedulers on one scenario.

The MANUAL plan is what actually happened: each recorded (flight date, drone)
becomes one route of the scenario's resource bundles. It is scored by the SAME
checker, cost functions and metrics as the rule baseline and the CP-SAT optimizer.

What the records do not contain is reconstructed, and stated as such:
* Stop order is not recorded. It is rebuilt by nearest neighbour from the base
  on the scenario's travel matrix (likely kinder to the manual plan than reality).
* Crews are not recorded as teams. Each day's routes are given crews in drone
  order (TEAM1, TEAM2, ...); a day with more routes than crews reuses a crew,
  which the checker then reports as a shared-resource conflict.
* A flight whose drone is ``not_recorded`` is given the lowest-numbered drone not
  already used that day (reused if none is free, and then reported).
* A leg missing from the travel matrix stays missing: its travel time is NaN and
  its distance unknown. It is never set to zero. The checker reports it, and
  travel totals are given over known legs together with the number missing.
Manual routes are timed without the working-day limit, so the checker can report
an overrun instead of the route being dropped. Manual flights before a job's hard
earliest date (the window start, when the scenario makes it hard) are kept and
reported as breaches, never moved.
"""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import date

import pandas as pd

from agriflight.scheduling.contracts import Scenario
from agriflight.scheduling.month_scenario import job_id
from agriflight.scheduling.outputs import ScheduleRun
from agriflight.scheduling.rule_baseline import (RouteDay, RouteInfeasible, ScheduleResult, Stop, service_minutes,
                                                 setup_minutes, simulate_route)

NOT_RECORDED = "not_recorded"


def nearest_neighbour_order(scenario: Scenario, depot: str, job_ids: list[str]) -> list[str]:
    """Visit order: nearest known leg first (ties by job id); with no known leg, the job nearest the depot."""
    left, here, order = sorted(job_ids), depot, []
    while left:
        known = [(scenario.leg(here, scenario.jobs[j].location_id).travel_minutes, j) for j in left
                 if scenario.leg(here, scenario.jobs[j].location_id)]
        if known:
            nxt = min(known)[1]
        else:
            from_depot = [(scenario.leg(depot, scenario.jobs[j].location_id).travel_minutes
                           if scenario.leg(depot, scenario.jobs[j].location_id) else math.inf, j) for j in left]
            nxt = min(from_depot)[1]
        order.append(nxt)
        left.remove(nxt)
        here = scenario.jobs[nxt].location_id
    return order


def _tolerant_route(scenario: Scenario, bundle, day: date, order: list[str]) -> RouteDay:
    """Timeline like ``simulate_route`` but a missing leg gives NaN time / unknown km instead of an error."""
    relaxed = replace(scenario, day_end_min=10 ** 6)
    try:
        return simulate_route(relaxed, bundle, day, order)
    except RouteInfeasible as exc:
        if exc.code != "MISSING_TRAVEL":
            raise
    t, loc, stops = float(scenario.day_start_min), bundle.depot_location_id, []
    for jid in order:
        job = scenario.jobs[jid]
        leg = scenario.leg(loc, job.location_id)
        travel = leg.travel_minutes if leg else math.nan
        arrival = t + travel
        setup, service = setup_minutes(job, bundle), service_minutes(job, bundle)
        end = arrival + setup + service
        stops.append(Stop(jid, job.location_id, loc, travel, leg.distance_km if leg else None, arrival, 0.0,
                          arrival, setup, service, end, 0.0, end))
        t, loc = end, job.location_id
    back = scenario.leg(loc, bundle.depot_location_id)
    back_t = back.travel_minutes if back else math.nan
    return RouteDay(bundle.bundle_id, day, bundle.depot_location_id, scenario.day_start_min, tuple(stops),
                    back_t, back.distance_km if back else None, t + back_t)


def manual_result(scenario: Scenario, flights: pd.DataFrame) -> tuple[ScheduleResult, pd.DataFrame]:
    """Recorded flights of the scenario's jobs as a ScheduleResult, plus a table of reconstruction notes."""
    f = flights.copy()
    f["day"] = pd.to_datetime(f["flight_date"]).dt.date
    f["job_id"] = f["farm_code"].map(job_id)
    f = f[f["job_id"].isin(scenario.jobs) & f["day"].isin(set(scenario.horizon))]   # this month only
    bundles = {b.bundle_id: b for b in scenario.bundles}
    teams = sorted({b.pilot_ids[0] for b in scenario.bundles})
    drones = sorted({b.equipment_ids[0] for b in scenario.bundles})
    routes, assignments, notes = [], {}, []
    for day, d in f.groupby("day", sort=True):
        groups = sorted(d.groupby("drone_code"), key=lambda kv: (kv[0] == NOT_RECORDED, kv[0]))
        used_drones: list[str] = []
        for i, (drone, g) in enumerate(groups):
            if drone == NOT_RECORDED or drone not in drones:
                free = [x for x in drones if x not in used_drones and x not in {k for k, _ in groups}]
                chosen = free[0] if free else drones[0]
                notes.append({"day": day, "kind": "drone_not_recorded" if drone == NOT_RECORDED else "drone_not_in_fleet",
                              "detail": f"{len(g)} flight(s) with drone {drone!r} given {chosen}"
                                        + ("" if free else " (no free drone: shared)")})
                drone = chosen
            used_drones.append(drone)
            team = teams[i % len(teams)]
            if i >= len(teams):
                notes.append({"day": day, "kind": "more_routes_than_crews",
                              "detail": f"{len(groups)} drone routes but {len(teams)} crews; {team} reused"})
            bundle = bundles[f"{team}_{drone}"]
            order = nearest_neighbour_order(scenario, bundle.depot_location_id, list(g["job_id"].unique()))
            routes.append(_tolerant_route(scenario, bundle, day, order))
            for j in order:
                assignments[j] = (bundle.bundle_id, day)
    unassigned = [{"job_id": j, "division_id": scenario.jobs[j].division_id, "status": "not flown in the records",
                   "reason_codes": "NOT_FLOWN", "detail": ""} for j in sorted(set(scenario.jobs) - set(assignments))]
    status = [{"day": r.day, "bundle_id": r.bundle_id, "operates": True, "reason": "RECORDED",
               "detail": f"{len(r.stops)} job(s)"} for r in routes]
    return ScheduleResult(scenario, routes, assignments, unassigned, status), pd.DataFrame(
        notes, columns=["day", "kind", "detail"])


def window_start(job) -> date:
    """The earliest allowed day: the hard earliest date if set, else the preferred window start."""
    return job.hard_earliest_date or job.preferred_window_start


def violations(result: ScheduleResult) -> pd.DataFrame:
    """Every breach of a model constraint, one row each (the checker reports counts and the first five)."""
    sc = result.scenario
    bundles = {b.bundle_id: b for b in sc.bundles}
    rows, users, seen = [], {}, set()
    for r in sorted(result.routes, key=lambda x: (x.day, x.bundle_id)):
        for s in r.stops:
            j = sc.jobs[s.job_id]
            if j.hard_earliest_date and r.day < j.hard_earliest_date:
                rows.append({"day": r.day, "bundle_id": r.bundle_id, "kind": "before_window_start",
                             "detail": f"{s.job_id} flown {(j.hard_earliest_date - r.day).days} day(s) before its "
                                       f"hard window start {j.hard_earliest_date}"})
        if (r.day, r.bundle_id) in seen:
            rows.append({"day": r.day, "bundle_id": r.bundle_id, "kind": "resource_shared",
                         "detail": "the same crew and drone carry two routes that day"})
        seen.add((r.day, r.bundle_id))
        for a, b, minutes, _ in r.legs:
            if minutes is None or math.isnan(minutes):
                rows.append({"day": r.day, "bundle_id": r.bundle_id, "kind": "missing_travel_leg",
                             "detail": f"{a} -> {b} not in the travel matrix"})
        if not math.isnan(r.return_min) and r.return_min > sc.day_end_min + 1e-6:
            rows.append({"day": r.day, "bundle_id": r.bundle_id, "kind": "exceeds_working_day",
                         "detail": f"returns {r.return_min - sc.day_end_min:.0f} min after the working-day end"})
        for rtype, rid in bundles[r.bundle_id].resources:
            if not sc.available(rtype, rid, r.day):
                rows.append({"day": r.day, "bundle_id": r.bundle_id, "kind": "resource_not_available",
                             "detail": f"{rtype} {rid} not available (e.g. not a working day)"})
            other = users.setdefault((r.day, rtype, rid), r.bundle_id)
            if other != r.bundle_id:
                rows.append({"day": r.day, "bundle_id": r.bundle_id, "kind": "resource_shared",
                             "detail": f"{rtype} {rid} also used by {other}"})
    return pd.DataFrame(rows, columns=["day", "bundle_id", "kind", "detail"])


def plan_metrics(run: ScheduleRun, status: str) -> dict:
    """The comparison metrics for any plan (manual, baseline or optimizer) on its scenario."""
    res, sc = run.result, run.result.scenario
    stops = [(r.day, s) for r in res.routes for s in r.stops]
    inside = sum(sc.jobs[s.job_id].preferred_window_start <= d <= sc.jobs[s.job_id].preferred_window_end
                 for d, s in stops)
    early = [(window_start(sc.jobs[s.job_id]) - d).days for d, s in stops if d < window_start(sc.jobs[s.job_id])]
    late = [(d - sc.jobs[s.job_id].preferred_window_end).days for d, s in stops
            if d > sc.jobs[s.job_id].preferred_window_end]
    legs = [leg for r in res.routes for leg in r.legs]
    known = [leg for leg in legs if leg[2] is not None and not math.isnan(leg[2])]
    km_known = [leg[3] for leg in legs if leg[3] is not None]
    failed = run.frames["checks"][~run.frames["checks"]["passed"]]
    v = violations(res)
    total_jobs = len(sc.jobs)
    return {
        "method / status": status,
        "jobs scheduled": f"{len(res.assignments)} of {total_jobs}",
        "jobs inside their window": f"{inside} of {total_jobs}",
        "jobs before window start (hard)": len(early),
        "jobs after window end (soft, late)": len(late),
        "lateness days (sum)": sum(late),
        "days outside window (sum)": sum(early) + sum(late),
        "drone-days used": len(res.routes),
        "travel legs (missing from matrix)": f"{len(legs)} ({len(legs) - len(known)})",
        "road km": (f"{sum(km_known):.0f}" if len(km_known) == len(legs)
                    else f"unknown ({sum(km_known):.0f} over {len(km_known)} known legs)"),
        "travel hours": (f"{sum(leg[2] for leg in known) / 60:.2f}" if len(known) == len(legs)
                         else f"unknown ({sum(leg[2] for leg in known) / 60:.2f} over {len(known)} known legs)"),
        "estimated cost (LKR)": ("n/a: no routes" if not res.routes else run.cost_summary["estimated_known_total_lkr"]
                                 if run.cost_summary["coverage_complete"] else "unknown: no cost rates in the "
                                                                              "shareable data"),
        "checker: checks failed": ("none" if failed.empty else
                                   "; ".join(f"{c} ({n})" for c, n in zip(failed["check"], failed["problems"]))),
        "constraint breaches listed": (", ".join(f"{k} {n}" for k, n in v["kind"].value_counts().sort_index().items())
                                       or "none"),
    }


def comparison_table(columns: dict[str, dict]) -> pd.DataFrame:
    """Metrics (rows) by plan (columns)."""
    keys = list(next(iter(columns.values())))
    return pd.DataFrame({name: [m[k] for k in keys] for name, m in columns.items()}, index=keys).rename_axis("metric")
