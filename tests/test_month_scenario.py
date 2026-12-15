"""Month scenario builder, manual-plan scoring and the optimizer warm start. Fictional fixtures only."""

from __future__ import annotations

import copy
import math
from datetime import date

import pandas as pd
import pytest

from agriflight.scheduling.contracts import format_hhmm, load_scenario
from agriflight.scheduling.month_eval import (comparison_table, manual_result, nearest_neighbour_order, plan_metrics,
                                              violations)
from agriflight.scheduling.month_scenario import build_month_scenario, job_id, write_scenario
from agriflight.scheduling.outputs import summarize_result
from agriflight.scheduling.rule_baseline import build_schedule

ASSUMPTIONS = {
    "scenario_id": "FICTION_2030_03_2DRONES", "month": "2030-03", "plan_source": "plan", "window_days": 5,
    "window_start_hard": False, "teams": 2, "drones": 2, "working_weekdays": ["Mon", "Tue", "Wed", "Thu", "Fri"],
    "working_day": {"start": "07:00", "end": "17:00", "break_minutes": 0, "break_after_minutes": 600},
    "flying_rate_ha_per_h": 70, "setup_h": 0.25, "symmetric_travel": True,
    "cadence": {"target_interval_days": 30, "operational_tolerance_days": 5, "proposal_tolerance_days": 5},
    "cost_rates_lkr": {"trip": None, "vehicle_day": None, "distance_km": None, "fuel_km": None,
                       "personnel_person_day": None, "allowance_person_day": None},
    "constraints_included": ["fictional"], "constraints_excluded": ["overnight stays"],
    "cost_categories_included": ["trip", "vehicle_day", "distance_km", "fuel_km", "personnel_person_day",
                                 "allowance_person_day"],
}


def frames():
    farms = pd.DataFrame({"farm_code": ["Farm A", "Farm B", "Farm C", "Farm D", "Farm E"],
                          "group_code": ["G01", "G01", "G02", "G02", ""],
                          "area_ha": ["70", "35", "140", "7", "10"]})
    # BASE <-> each farm, and same-group pairs only (one direction each, as published)
    travel = pd.DataFrame([("BASE", "Farm A", "base_to_farm", "20", "0.5"), ("BASE", "Farm B", "base_to_farm", "25", "0.5"),
                           ("BASE", "Farm C", "base_to_farm", "60", "1.0"), ("BASE", "Farm D", "base_to_farm", "65", "1.25"),
                           ("BASE", "Farm E", "base_to_farm", "200", "4.0"), ("Farm A", "Farm B", "same_group", "5", "0.25"),
                           ("Farm C", "Farm D", "same_group", "5", "0.0")],
                          columns=["from_code", "to_code", "pair_type", "road_km", "travel_h"])
    flights = pd.DataFrame([("2030-02-26", "D1", "Farm A"),                       # previous month: not a job
                            ("2030-03-04", "D1", "Farm A"), ("2030-03-04", "D1", "Farm C"),   # cross-group day
                            ("2030-03-05", "D2", "Farm B"), ("2030-03-05", "not_recorded", "Farm D"),
                            ("2030-03-05", "D1", "Farm E"),                       # 3 routes, 2 crews; long trip
                            ], columns=["flight_date", "drone_code", "farm_code"])
    pva = pd.DataFrame([("Farm A", "plan", "2030-03-02", "2030-03-04"), ("Farm A", "plan", "2030-02-20", "2030-02-26"),
                        ("Farm B", "plan", "2030-03-05", "2030-03-05"), ("Farm C", "plan", "2030-03-01", "2030-03-04"),
                        ("Farm D", "plan", "2030-03-12", "2030-03-05"), ("Farm D", "tracker", "2030-03-01", "2030-03-05"),
                        ("Farm E", "tracker", "2030-03-05", "2030-03-05")],      # E: no plan-source date
                       columns=["farm_code", "plan_source", "planned_date", "completed_date"])
    return flights, farms, travel, pva


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    flights, farms, travel, pva = frames()
    out, meta, left_out = build_month_scenario(flights, farms, travel, pva, ASSUMPTIONS)
    folder = tmp_path_factory.mktemp("scenario")
    write_scenario(out, meta, folder)
    return load_scenario(folder), out, meta, left_out


def test_jobs_due_dates_and_windows(built):
    sc, out, meta, left_out = built
    assert sorted(sc.jobs) == ["J_Farm_A", "J_Farm_B", "J_Farm_C", "J_Farm_D"]
    a = sc.jobs["J_Farm_A"]
    assert a.planning_due_date == date(2030, 3, 2)                 # the plan row of THIS month's flight
    assert (a.preferred_window_start, a.preferred_window_end) == (date(2030, 2, 25), date(2030, 3, 7))
    assert a.hard_earliest_date is None and a.hard_latest_date is None        # the window is soft
    assert sc.jobs["J_Farm_D"].planning_due_date == date(2030, 3, 12)          # plan source, not tracker
    assert left_out.to_dict("records") == [{"farm_code": "Farm E", "flight_date": date(2030, 3, 5),
                                            "reason": "no plan planned date for this flight"}]
    assert meta["assumptions"] == ASSUMPTIONS and sc.data_origin == "anonymised_shareable"


def test_travel_resources_and_costs(built):
    sc = built[0]
    assert sc.leg("Farm A", "Farm B").travel_minutes == 15 and sc.leg("Farm B", "Farm A").travel_minutes == 15
    assert sc.leg("Farm A", "Farm C") is None                      # not published: missing, never zero
    assert sc.leg("Farm C", "Farm D").travel_minutes == 0          # a published (rounded) zero stays zero
    assert sc.leg("BASE", "Farm E") is None                        # Farm E is not a job
    assert [b.bundle_id for b in sc.bundles] == ["TEAM1_D1", "TEAM1_D2", "TEAM2_D1", "TEAM2_D2"]
    b = sc.bundles[0]
    assert b.work_rate_ha_per_hour == 70 and b.setup_min == 15
    assert sc.available("pilot", "TEAM1", date(2030, 3, 4)) and not sc.available("pilot", "TEAM1", date(2030, 3, 9))
    assert all(r.amount_lkr is None for r in sc.cost_rates)        # unknown, not zero


def test_assumptions_are_required():
    flights, farms, travel, pva = frames()
    bad = {k: v for k, v in ASSUMPTIONS.items() if k != "flying_rate_ha_per_h"}
    with pytest.raises(ValueError, match="flying_rate_ha_per_h"):
        build_month_scenario(flights, farms, travel, pva, bad)
    worse = copy.deepcopy(ASSUMPTIONS)
    worse["working_weekdays"] = ["Funday"]
    with pytest.raises(ValueError):
        build_month_scenario(flights, farms, travel, pva, worse)


def test_manual_plan_is_scored_and_breaches_are_listed(built):
    sc = built[0]
    flights = frames()[0]
    manual, notes = manual_result(sc, flights)
    assert set(manual.assignments) == set(sc.jobs)                 # the February flight is ignored
    assert len(manual.routes) == 3
    cross = next(r for r in manual.routes if r.day == date(2030, 3, 4))
    assert [s.job_id for s in cross.stops] == ["J_Farm_A", "J_Farm_C"]   # nearest from base first
    assert math.isnan(cross.stops[1].travel_minutes) and cross.stops[1].distance_km is None
    v = violations(manual)
    assert (v["kind"] == "missing_travel_leg").sum() == 1
    assert set(notes["kind"]) == {"drone_not_recorded"}            # 2 routes on 5 March, 2 crews: no reuse
    run = summarize_result(manual)
    checks = run.frames["checks"].set_index("check")
    assert not checks.loc["route_continuity", "passed"]
    m = plan_metrics(run, "manual")
    assert m["jobs scheduled"] == "4 of 4" and m["drone-days used"] == 3
    assert m["road km"].startswith("unknown") and m["travel hours"].startswith("unknown")
    assert m["estimated cost (LKR)"].startswith("unknown")
    assert "missing_travel_leg 1" in m["constraint breaches listed"]
    assert format_hhmm(math.nan) == "unknown" and format_hhmm(75) == "01:15"


def test_more_routes_than_crews_and_overruns_are_reported(built):
    sc = built[0]
    flights = pd.DataFrame([("2030-03-06", "D1", "Farm A"), ("2030-03-06", "D2", "Farm B"),
                            ("2030-03-06", "not_recorded", "Farm C")], columns=["flight_date", "drone_code", "farm_code"])
    manual, notes = manual_result(sc, flights)
    assert "more_routes_than_crews" in set(notes["kind"])
    kinds = set(violations(manual)["kind"])
    assert "resource_shared" in kinds
    assert not summarize_result(manual).frames["checks"].set_index("check").loc[
        "resource_conflicts_and_availability", "passed"]
    long = pd.DataFrame([("2030-03-06", "D1", "Farm C")] * 1 + [("2030-03-06", "D1", "Farm D")],
                        columns=["flight_date", "drone_code", "farm_code"])
    sc2 = copy.copy(sc)
    sc2.day_end_min = sc.day_start_min + 120                       # a 2 h day makes the route overrun
    over = violations(manual_result(sc2, long)[0])
    assert "exceeds_working_day" in set(over["kind"])


def test_nearest_neighbour_order_is_deterministic(built):
    sc = built[0]
    assert nearest_neighbour_order(sc, "BASE", ["J_Farm_B", "J_Farm_A"]) == ["J_Farm_A", "J_Farm_B"]
    assert nearest_neighbour_order(sc, "BASE", ["J_Farm_D", "J_Farm_A", "J_Farm_C"]) == [
        "J_Farm_A", "J_Farm_C", "J_Farm_D"]    # A -> (no known leg to C/D) -> C nearest base -> D


def test_baseline_and_comparison_table(built):
    sc = built[0]
    base = summarize_result(build_schedule(sc))
    assert base.checks_passed
    table = comparison_table({"Rule baseline": plan_metrics(base, "baseline"),
                              "MANUAL": plan_metrics(summarize_result(manual_result(sc, frames()[0])[0]), "manual")})
    assert list(table.columns) == ["Rule baseline", "MANUAL"]
    assert table.loc["jobs scheduled", "Rule baseline"] == "4 of 4"
    assert job_id("Farm AB") == "J_Farm_AB"


def test_optimizer_warm_start_keeps_the_model(built):
    pytest.importorskip("ortools")
    from agriflight.scheduling.optimizer import OptimizerConfig, _Model, baseline_hint, optimize
    sc = built[0]
    base = build_schedule(sc)
    hint = baseline_hint(_Model(sc), base)
    assert sum(hint.values()) > 0
    cold = optimize(sc, OptimizerConfig(time_limit_s=20))
    warm = optimize(sc, OptimizerConfig(time_limit_s=20, hint_from_baseline=True))
    assert warm.model_size["warm_start"].startswith("baseline hint completed")
    assert warm.stages[0]["objective_value"] == cold.stages[0]["objective_value"] == len(sc.jobs)
    assert summarize_result(warm.result).checks_passed


# --- stage 8a: hard window start, lateness metrics, weekly rolling CP-SAT ---------------------------------

def _hard(**changes):
    a = copy.deepcopy(ASSUMPTIONS)
    a.update(window_start_hard=True, **changes)
    return a


def _scenario(tmp_path, flights, farms, travel, pva, assumptions):
    out, meta, _ = build_month_scenario(flights, farms, travel, pva, assumptions)
    write_scenario(out, meta, tmp_path)
    return load_scenario(tmp_path)


def test_window_start_is_hard_and_end_is_soft(tmp_path):
    flights, farms, travel, pva = frames()
    sc = _scenario(tmp_path, flights, farms, travel, pva, _hard())
    d = sc.jobs["J_Farm_D"]
    assert d.hard_earliest_date == d.preferred_window_start == date(2030, 3, 7) and d.hard_latest_date is None
    base = build_schedule(sc)
    assert all(day >= sc.jobs[j].hard_earliest_date for j, (_, day) in base.assignments.items())
    manual = manual_result(sc, flights)[0]                          # Farm D flown 5 March: 2 days early
    v = violations(manual)
    early = v[v["kind"] == "before_window_start"]
    assert len(early) == 1 and "J_Farm_D" in early.iloc[0]["detail"]
    run = summarize_result(manual)
    hard = run.frames["checks"].set_index("check").loc["hard_constraints"]
    assert not hard["passed"] and "J_Farm_D: scheduled outside hard dates" in hard["detail"]
    m = plan_metrics(run, "manual")
    assert m["jobs before window start (hard)"] == 1 and m["days outside window (sum)"] == 2
    assert plan_metrics(summarize_result(base), "baseline")["jobs before window start (hard)"] == 0
    bad = _hard()
    bad["window_start_hard"] = "yes"
    with pytest.raises(ValueError, match="window_start_hard"):
        build_month_scenario(flights, farms, travel, pva, bad)


def _busy_month():
    """Eight whole-day jobs (560 ha each), all planned 6 March 2030, one crew and one drone."""
    codes = [f"Farm {c}" for c in "ABCDEFGH"]
    farms = pd.DataFrame({"farm_code": codes, "group_code": ["G01"] * 8, "area_ha": ["560"] * 8})
    travel = pd.DataFrame([("BASE", c, "base_to_farm", "25", "0.472") for c in codes],
                          columns=["from_code", "to_code", "pair_type", "road_km", "travel_h"])
    flights = pd.DataFrame([("2030-03-06", "D1", c) for c in codes], columns=["flight_date", "drone_code", "farm_code"])
    pva = pd.DataFrame([(c, "plan", "2030-03-06", "2030-03-06") for c in codes],
                       columns=["farm_code", "plan_source", "planned_date", "completed_date"])
    return flights, farms, travel, pva


def test_lateness_metrics(tmp_path):
    flights, farms, travel, pva = _busy_month()
    sc = _scenario(tmp_path, flights, farms, travel, pva, _hard(teams=1, drones=1))
    base = summarize_result(build_schedule(sc))
    m = plan_metrics(base, "baseline")
    assert m["jobs scheduled"] == "8 of 8" and m["jobs before window start (hard)"] == 0
    # one job a working day from Fri 1 March: 1, 4-8 and 11 March inside (window ends 11 March), 12 March late
    assert m["jobs after window end (soft, late)"] == 1 and m["lateness days (sum)"] == 1


def test_weekly_rolling_carries_jobs_forward_and_fixes_weeks(tmp_path):
    pytest.importorskip("ortools")
    from agriflight.scheduling.optimizer import OptimizerConfig
    from agriflight.scheduling.rolling import optimize_weekly, working_weeks
    flights, farms, travel, pva = _busy_month()
    sc = _scenario(tmp_path, flights, farms, travel, pva, _hard(teams=1, drones=1))
    weeks = working_weeks(sc.horizon)
    assert [(w[0].day, w[-1].day) for w in weeks] == [(1, 1), (4, 8), (11, 15), (18, 22), (25, 29)]  # 1 Mar = Fri
    out = optimize_weekly(sc, OptimizerConfig(time_limit_s=10, hint_from_baseline=True))
    assert [w["jobs_offered"] for w in out.weeks] == [8, 7, 2, 0, 0]       # unscheduled jobs carried forward
    assert [w["jobs_scheduled"] for w in out.weeks] == [1, 5, 2, 0, 0]
    assert out.weeks[1]["status_label"] == "optimal_for_stated_model"
    assert out.weeks[1]["warm_start"].startswith("baseline hint completed")
    assert out.weeks[3]["status_label"] == "no jobs offered"
    first = {j for j, (_, d) in out.result.assignments.items() if d == date(2030, 3, 1)}
    assert len(first) == 1                                                  # week 1 kept as solved (fixed)
    run = summarize_result(out.result)
    assert run.checks_passed and len(out.result.assignments) == 8
    m = plan_metrics(run, "weekly")
    assert m["jobs before window start (hard)"] == 0 and m["lateness days (sum)"] == 1


def test_presolve_off_gives_the_same_stage1_result(built):
    pytest.importorskip("ortools")
    from agriflight.scheduling.optimizer import OptimizerConfig, optimize
    sc = built[0]
    on = optimize(sc, OptimizerConfig(time_limit_s=20, hint_from_baseline=True))
    off = optimize(sc, OptimizerConfig(time_limit_s=20, hint_from_baseline=True, presolve=False))
    assert off.config["presolve"] is False and on.config["presolve"] is True
    assert off.stages[0]["objective_value"] == on.stages[0]["objective_value"] == len(sc.jobs)
    assert summarize_result(off.result).checks_passed
