from __future__ import annotations

import pandas as pd
import pytest

from agriflight.utilisation.fleet import (
    ABOVE_CAPACITY, LIGHT_DAY, FleetAssumptions, daily_fleet, drone_day_log, monthly_utilisation,
    period_totals, prepare_flights,
)
from utilisation_fixtures import demo_flights

A = FleetAssumptions(drones=3, capacity_ha_per_drone_day=500, light_day_share=0.25)


def _clean():
    clean, issues = prepare_flights(demo_flights())
    assert issues.empty
    return clean


def test_prepare_reports_bad_rows_without_repairing():
    raw = pd.concat([demo_flights(), pd.DataFrame([
        ("bad", "D1", "U-09", "10"), ("2030-03-06", "", "U-10", "10"),
        ("2030-03-06", "D1", "U-11", ""), ("2030-03-06", "D1", "U-12", "-5"),
    ], columns=["flight_date", "drone_id", "unit_id", "area_ha"])], ignore_index=True)
    clean, issues = prepare_flights(raw)
    assert len(clean) == 5
    assert set(issues["issue"]) == {"invalid date", "missing drone",
                                    "missing or non-numeric area", "negative area"}


def test_missing_column_raises():
    with pytest.raises(ValueError, match="area_ha"):
        prepare_flights(demo_flights().drop(columns="area_ha"))


def test_drone_day_flags():
    ddl = drone_day_log(_clean(), A).set_index(["flight_date", "drone_id"])
    assert ddl.loc[(pd.Timestamp("2030-03-04"), "D1"), "ha_flown"] == 550
    assert ddl.loc[(pd.Timestamp("2030-03-04"), "D1"), "flag"] == ABOVE_CAPACITY
    assert ddl.loc[(pd.Timestamp("2030-03-04"), "D2"), "flag"] == LIGHT_DAY
    assert ddl.loc[(pd.Timestamp("2030-03-05"), "D1"), "flag"] == ""   # 200/500 = 0.4


def test_daily_fleet_counts_drones_and_zero_days():
    d = daily_fleet(_clean(), A, "2030-03-04", "2030-03-10").set_index("date")
    assert d.loc["2030-03-04", "drones_flying"] == 2
    assert d.loc["2030-03-06", "ha_flown"] == 0 and d.loc["2030-03-06", "drones_flying"] == 0
    assert d["is_working_day"].sum() == 5


def test_monthly_utilisation_arithmetic():
    m = monthly_utilisation(_clean(), A, "2030-03-04", "2030-03-10").iloc[0]
    assert m["working_days"] == 5 and m["ha_flown"] == 900 and m["farm_flights"] == 5
    assert m["drone_days_used"] == 4                     # incl. the Saturday drone-day
    assert m["fleet_capacity_ha"] == 5 * 3 * 500
    assert m["fleet_utilisation"] == pytest.approx(900 / 7500)
    assert m["drones_needed_per_working_day"] == pytest.approx(900 / 2500)
    assert m["ha_per_drone_day_used"] == pytest.approx(225)
    assert m["unused_drone_days"] == 15 - 4
    assert m["days_all_drones_flew"] == 0 and m["max_drones_same_day"] == 2


def test_period_totals_recompute_ratios_not_average():
    flights = pd.concat([_clean(), prepare_flights(pd.DataFrame(
        [("2030-04-01", "D1", "U-20", "500")],
        columns=["flight_date", "drone_id", "unit_id", "area_ha"]))[0]], ignore_index=True)
    monthly = monthly_utilisation(flights, A, "2030-03-04", "2030-04-30")
    tot = period_totals(monthly, A)
    assert tot["ha_flown"] == 1400
    assert tot["fleet_utilisation"] == pytest.approx(1400 / (tot["working_days"] * 1500))
    assert tot["fleet_utilisation"] != pytest.approx(monthly["fleet_utilisation"].mean())


def test_flights_outside_period_are_excluded():
    m = monthly_utilisation(_clean(), A, "2030-03-05", "2030-03-08")
    assert m["ha_flown"].sum() == 200


def test_assumption_validation():
    with pytest.raises(ValueError):
        FleetAssumptions(drones=0, capacity_ha_per_drone_day=500, light_day_share=0.25)
    with pytest.raises(ValueError):
        FleetAssumptions(drones=3, capacity_ha_per_drone_day=0, light_day_share=0.25)
