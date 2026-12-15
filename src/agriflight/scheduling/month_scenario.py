"""Build a one-month scheduling scenario from the anonymised shareable dataset.

The scenario uses the existing scheduling contract (see ``contracts.py``). Every
planning assumption comes from an explicit assumptions dictionary (a JSON file)
and is copied into ``scenario.json``; none is hard-coded here.

* Jobs: the farms flown in the month (``flights.csv``), one job per farm.
* Due date: the farm's planned date from ``plan_vs_actual.csv`` for the chosen
  plan source (the row whose completed date is the farm's flight date). The
  preferred window is due date +/- ``window_days``. With ``window_start_hard``
  (student decision, 15 December 2026) the window START is also the job's hard
  earliest date: no plan may fly a farm before planned date - ``window_days``.
  The window END stays soft: lateness is penalised and reported, never used to
  exclude a job. A farm without such a planned date is not given an invented
  date; it is reported and left out.
* Travel: ``travel_matrix.csv`` (full BASE/farm matrix, rounded to 5 km).
  Each published pair is used in both directions when ``symmetric_travel`` is set.
  Any pair not published is a missing route, never zero travel.
* Resources: ``teams`` crews (each with one vehicle) x ``drones`` drones. A
  bundle is one crew with one drone; whole-day exclusivity of shared resources
  means at most one bundle per crew and per drone each day.
* Flying time: area / ``flying_rate_ha_per_h`` plus ``setup_h`` per farm.
* Costs: the shareable data has no cost rates, so every rate is blank (unknown,
  never zero) unless the assumptions supply one.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

BASE = "BASE"
WEEKDAYS = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}
REQUIRED_ASSUMPTIONS = ("scenario_id", "month", "plan_source", "window_days", "window_start_hard", "teams", "drones", "working_weekdays",
                        "working_day", "flying_rate_ha_per_h", "setup_h", "symmetric_travel", "cadence",
                        "cost_rates_lkr", "constraints_included", "constraints_excluded",
                        "cost_categories_included")


def job_id(farm_code: str) -> str:
    return "J_" + farm_code.replace(" ", "_")


def _month_bounds(month: str) -> tuple[date, date]:
    start = date.fromisoformat(f"{month}-01")
    nxt = date(start.year + (start.month == 12), start.month % 12 + 1, 1)
    return start, nxt - timedelta(days=1)


def check_assumptions(a: dict) -> None:
    missing = [k for k in REQUIRED_ASSUMPTIONS if k not in a]
    if missing:
        raise ValueError(f"assumptions missing: {missing}")
    if int(a["teams"]) < 1 or int(a["drones"]) < 1:
        raise ValueError("teams and drones must be at least 1")
    if float(a["flying_rate_ha_per_h"]) <= 0:
        raise ValueError("flying_rate_ha_per_h must be positive")
    if not isinstance(a["window_start_hard"], bool):
        raise ValueError("window_start_hard must be true or false")
    bad = [d for d in a["working_weekdays"] if d not in WEEKDAYS]
    if bad:
        raise ValueError(f"unknown weekday names: {bad}")


def month_jobs(flights: pd.DataFrame, plan_vs_actual: pd.DataFrame, month: str, plan_source: str,
               window_days: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Farms flown in ``month`` with their planned date; and the farms left out (with the reason)."""
    start, end = _month_bounds(month)
    f = flights.copy()
    f["flight_date"] = pd.to_datetime(f["flight_date"]).dt.date
    f = f[(f["flight_date"] >= start) & (f["flight_date"] <= end)]
    first = f.sort_values(["flight_date", "farm_code"]).groupby("farm_code", as_index=False).first()
    p = plan_vs_actual[(plan_vs_actual["plan_source"] == plan_source) & (plan_vs_actual["planned_date"] != "")
                       & (plan_vs_actual["completed_date"] != "")].copy()
    p["planned_date"] = pd.to_datetime(p["planned_date"]).dt.date
    p["completed_date"] = pd.to_datetime(p["completed_date"]).dt.date
    match = first[["farm_code", "flight_date"]].merge(p[["farm_code", "planned_date", "completed_date"]],
                                                      on="farm_code")
    match = match[match["completed_date"] == match["flight_date"]]
    planned = match.groupby("farm_code")["planned_date"].min()      # earliest plan row for that flight
    m = first[["farm_code", "flight_date"]].copy()
    m["planned_date"] = m["farm_code"].map(planned)
    left_out = m[m["planned_date"].isna()].assign(reason=f"no {plan_source} planned date for this flight")
    jobs = m[m["planned_date"].notna()].copy()
    jobs["window_start"] = jobs["planned_date"].map(lambda d: d - timedelta(days=window_days))
    jobs["window_end"] = jobs["planned_date"].map(lambda d: d + timedelta(days=window_days))
    return jobs.reset_index(drop=True), left_out[["farm_code", "flight_date", "reason"]].reset_index(drop=True)


def build_month_scenario(flights: pd.DataFrame, farms: pd.DataFrame, travel_matrix: pd.DataFrame,
                         plan_vs_actual: pd.DataFrame, assumptions: dict) -> tuple[dict[str, pd.DataFrame], dict, pd.DataFrame]:
    """Return (csv frames by file name, scenario.json dict, farms left out)."""
    a = assumptions
    check_assumptions(a)
    prov = f"derived from data/shareable by scripts/build_november_scenario.py ({a['scenario_id']})"
    jobs, left_out = month_jobs(flights, plan_vs_actual, a["month"], a["plan_source"], int(a["window_days"]))
    fm = farms.set_index("farm_code")
    area = pd.to_numeric(jobs["farm_code"].map(fm["area_ha"]), errors="coerce")
    no_area = jobs[area.isna()]
    if not no_area.empty:
        left_out = pd.concat([left_out, no_area[["farm_code", "flight_date"]].assign(reason="area unknown")],
                             ignore_index=True)
        jobs, area = jobs[area.notna()].reset_index(drop=True), area[area.notna()].reset_index(drop=True)
    setup_min = round(float(a["setup_h"]) * 60, 6)
    job_rows = [{
        "job_id": job_id(r.farm_code), "division_id": str(fm.at[r.farm_code, "group_code"]) or "no_group",
        "location_id": r.farm_code, "required_area_ha": f"{ha:g}", "service_duration_min": "", "setup_min": "",
        "planning_due_date": r.planned_date.isoformat(), "preferred_window_start": r.window_start.isoformat(),
        "preferred_window_end": r.window_end.isoformat(),
        "hard_earliest_date": r.window_start.isoformat() if a["window_start_hard"] else "", "hard_latest_date": "",
        "blocked_dates": "", "access_start": "", "access_end": "", "required_vehicle_type": "",
        "required_equipment_type": "", "required_skills": "", "input_status": "assumption", "provenance": prov}
        for r, ha in zip(jobs.itertuples(), area)]

    farm_codes = sorted(jobs["farm_code"])
    places = set(farm_codes) | {BASE}
    locations = [{"location_id": BASE, "location_kind": "depot", "access_point_verified": "False", "provenance": prov}]
    locations += [{"location_id": c, "location_kind": "job_site", "access_point_verified": "False", "provenance": prov}
                  for c in farm_codes]

    legs: dict[tuple[str, str], dict] = {}
    for r in travel_matrix.itertuples():
        if r.from_code not in places or r.to_code not in places or r.from_code == r.to_code:
            continue
        row = {"travel_minutes": f"{float(r.travel_h) * 60:g}", "distance_km": f"{float(r.road_km):g}"}
        legs[(r.from_code, r.to_code)] = {**row, "source": f"travel_matrix.csv {r.pair_type} (rounded)"}
        if a["symmetric_travel"] and (r.to_code, r.from_code) not in legs:
            legs[(r.to_code, r.from_code)] = {**row, "source": f"travel_matrix.csv {r.pair_type} (rounded; reverse "
                                                               "direction assumed equal)"}
    travel = [{"from_location_id": k[0], "to_location_id": k[1], **v, "provenance": prov}
              for k, v in sorted(legs.items())]

    teams = [f"TEAM{t}" for t in range(1, int(a["teams"]) + 1)]
    drones = [f"D{d}" for d in range(1, int(a["drones"]) + 1)]
    pilots = [{"pilot_id": t, "skills": "", "input_status": "assumption", "provenance": prov} for t in teams]
    vehicles = [{"vehicle_id": f"VEH_{t}", "vehicle_type": "unspecified", "input_status": "assumption",
                 "provenance": prov} for t in teams]
    equipment = [{"equipment_id": d, "equipment_type": "drone", "input_status": "assumption", "provenance": prov}
                 for d in drones]
    bundles = [{"bundle_id": f"{t}_{d}", "depot_location_id": BASE, "pilot_ids": t, "vehicle_id": f"VEH_{t}",
                "equipment_ids": d, "work_rate_ha_per_hour": f"{float(a['flying_rate_ha_per_h']):g}",
                "setup_min": f"{setup_min:g}", "input_status": "assumption", "provenance": prov}
               for t in teams for d in drones]

    start, end = _month_bounds(a["month"])
    working = {WEEKDAYS[d] for d in a["working_weekdays"]}
    availability = []
    day = start
    while day <= end:
        ok = str(day.weekday() in working)
        for rtype, ids in (("pilot", teams), ("vehicle", [f"VEH_{t}" for t in teams]), ("equipment", drones)):
            availability += [{"resource_type": rtype, "resource_id": i, "date": day.isoformat(), "available": ok,
                              "provenance": prov} for i in ids]
        day += timedelta(days=1)

    rates = a["cost_rates_lkr"]
    cost_rates = [{"rate_id": f"RATE_{c.upper()}", "category": c, "applies_to": "*",
                   "amount_lkr": "" if rates.get(c) is None else f"{float(rates[c]):g}", "includes_fuel": "",
                   "input_status": "assumption",
                   "provenance": prov if rates.get(c) is not None else "no rate in the anonymised shareable dataset "
                                                                       "(unknown, not zero)"}
                  for c in a["cost_categories_included"]]

    meta = {
        "scenario_id": a["scenario_id"], "data_origin": "anonymised_shareable", "timezone": "Asia/Colombo",
        "horizon_start": start.isoformat(), "horizon_end": end.isoformat(), "capacity_mode": "declared_assumption",
        "working_day": a["working_day"], "cadence": a["cadence"],
        "constraints_included": a["constraints_included"], "constraints_excluded": a["constraints_excluded"],
        "cost_categories_included": a["cost_categories_included"], "provenance": prov,
        "assumptions": a,
        "derived": {"jobs": len(job_rows), "farms_left_out": left_out.to_dict("records"),
                    "travel_entries": len(travel), "bundles": len(bundles)},
        "notes": a.get("notes", ""),
    }
    frames = {"jobs.csv": job_rows, "locations.csv": locations, "travel.csv": travel, "pilots.csv": pilots,
              "vehicles.csv": vehicles, "equipment.csv": equipment, "bundles.csv": bundles,
              "availability.csv": availability, "cost_rates.csv": cost_rates}
    return {k: pd.DataFrame(v) for k, v in frames.items()}, meta, left_out


def write_scenario(frames: dict[str, pd.DataFrame], meta: dict, folder: Path) -> None:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, frame in frames.items():
        frame.to_csv(folder / name, index=False, encoding="utf-8", lineterminator="\n")
    (folder / "scenario.json").write_text(json.dumps(meta, indent=2, default=str) + "\n", encoding="utf-8")
