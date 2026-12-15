"""Fleet utilisation from a flight log.

A *flight* is one unit (farm or division) flown by one drone on one date with
a recorded area. Capacity is an explicit planning assumption supplied by the
caller (hectares one drone can cover in one day); it is not estimated here and
has no default.

Definitions (matching the private analysis workbook of 1 December 2026):

* drone-day used = a (drone, date) pair with at least one flight;
* working days = Monday to Friday (public holidays not modelled);
* fleet capacity = working days x drones x capacity per drone-day;
* utilisation = hectares flown / fleet capacity;
* drones needed per working day = hectares / (working days x capacity);
* unused drone-days = working days x drones - drone-days used (weekend flights
  are counted as used drone-days, so this can understate idle capacity).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

FLIGHT_COLUMNS = ("flight_date", "drone_id", "unit_id", "area_ha")
ABOVE_CAPACITY = "Above capacity"
LIGHT_DAY = "Light day"


@dataclass(frozen=True)
class FleetAssumptions:
    drones: int
    capacity_ha_per_drone_day: float
    light_day_share: float

    def __post_init__(self) -> None:
        if int(self.drones) != self.drones or self.drones < 1:
            raise ValueError("drones must be a positive integer")
        if not self.capacity_ha_per_drone_day > 0:
            raise ValueError("capacity_ha_per_drone_day must be positive")
        if not 0 < self.light_day_share < 1:
            raise ValueError("light_day_share must be in (0, 1)")


def prepare_flights(flights: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Validate a flight log. Returns ``(clean, issues)``; bad rows are reported, not repaired."""
    missing = [c for c in FLIGHT_COLUMNS if c not in flights.columns]
    if missing:
        raise ValueError(f"flight log missing columns {missing}")
    df = flights.copy()
    df["source_row"] = range(1, len(df) + 1)
    df["flight_date"] = pd.to_datetime(df["flight_date"], errors="coerce").dt.normalize()
    df["area_ha"] = pd.to_numeric(df["area_ha"], errors="coerce")
    for col in ("drone_id", "unit_id"):
        df[col] = df[col].astype("string").str.strip().replace("", pd.NA)

    checks = {
        "invalid date": df["flight_date"].isna(),
        "missing drone": df["drone_id"].isna(),
        "missing unit": df["unit_id"].isna(),
        "missing or non-numeric area": df["area_ha"].isna(),
        "negative area": df["area_ha"] < 0,
    }
    issues = [{"source_row": int(r), "issue": name}
              for name, mask in checks.items() for r in df.loc[mask, "source_row"]]
    bad = np.zeros(len(df), dtype=bool)
    for mask in checks.values():
        bad |= mask.fillna(False).to_numpy()
    clean = df[~bad].reset_index(drop=True)
    return clean, pd.DataFrame(issues, columns=["source_row", "issue"])


def drone_day_log(flights: pd.DataFrame, a: FleetAssumptions) -> pd.DataFrame:
    """Hectares each drone flew each day, as a share of daily capacity, with a flag."""
    out = flights.groupby(["flight_date", "drone_id"], as_index=False).agg(
        units_flown=("unit_id", "nunique"), flights=("unit_id", "size"), ha_flown=("area_ha", "sum"))
    out["month"] = out["flight_date"].dt.to_period("M").dt.to_timestamp()
    out["share_of_daily_capacity"] = out["ha_flown"] / a.capacity_ha_per_drone_day
    out["flag"] = np.select([out["share_of_daily_capacity"] > 1,
                             out["share_of_daily_capacity"] < a.light_day_share],
                            [ABOVE_CAPACITY, LIGHT_DAY], default="")
    return out.sort_values(["flight_date", "drone_id"]).reset_index(drop=True)


def daily_fleet(flights: pd.DataFrame, a: FleetAssumptions,
                start: str | pd.Timestamp, end: str | pd.Timestamp) -> pd.DataFrame:
    """One row per calendar day: drones flying and hectares flown."""
    days = pd.DataFrame({"date": pd.date_range(pd.Timestamp(start), pd.Timestamp(end), freq="D")})
    days["month"] = days["date"].dt.to_period("M").dt.to_timestamp()
    days["is_working_day"] = days["date"].dt.day_of_week < 5
    per_day = flights.groupby("flight_date").agg(
        drones_flying=("drone_id", "nunique"), flights=("unit_id", "size"),
        ha_flown=("area_ha", "sum")).reset_index().rename(columns={"flight_date": "date"})
    days = days.merge(per_day, on="date", how="left")
    days[["drones_flying", "flights"]] = days[["drones_flying", "flights"]].fillna(0).astype(int)
    days["ha_flown"] = days["ha_flown"].fillna(0.0)
    days["share_of_fleet_capacity"] = days["ha_flown"] / (a.drones * a.capacity_ha_per_drone_day)
    return days


def _ratios(df: pd.DataFrame, a: FleetAssumptions) -> pd.DataFrame:
    cap = a.capacity_ha_per_drone_day
    df["fleet_capacity_ha"] = df["working_days"] * a.drones * cap
    df["fleet_utilisation"] = df["ha_flown"] / df["fleet_capacity_ha"].where(df["fleet_capacity_ha"] > 0)
    df["drone_days_needed_at_capacity"] = df["ha_flown"] / cap
    df["drones_needed_per_working_day"] = (
        df["ha_flown"] / (df["working_days"] * cap).where(df["working_days"] > 0))
    df["ha_per_drone_day_used"] = df["ha_flown"] / df["drone_days_used"].where(df["drone_days_used"] > 0)
    df["unused_drone_days"] = df["working_days"] * a.drones - df["drone_days_used"]
    return df


def monthly_utilisation(flights: pd.DataFrame, a: FleetAssumptions,
                        start: str | pd.Timestamp, end: str | pd.Timestamp) -> pd.DataFrame:
    """Fleet utilisation per month for flights inside [start, end]."""
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    flights = flights[(flights["flight_date"] >= start) & (flights["flight_date"] <= end)]
    days = daily_fleet(flights, a, start, end)
    ddl = drone_day_log(flights, a)

    m = days.groupby("month").agg(
        working_days=("is_working_day", "sum"),
        days_with_flight=("drones_flying", lambda s: int((s > 0).sum())),
        farm_flights=("flights", "sum"),
        ha_flown=("ha_flown", "sum"),
        max_drones_same_day=("drones_flying", "max"),
        days_all_drones_flew=("drones_flying", lambda s: int((s >= a.drones).sum())),
    ).reset_index()
    used = ddl.groupby("month").size().rename("drone_days_used").reset_index()
    m = m.merge(used, on="month", how="left")
    m["drone_days_used"] = m["drone_days_used"].fillna(0).astype(int)
    m["working_days"] = m["working_days"].astype(int)
    return _ratios(m, a)


def period_totals(monthly: pd.DataFrame, a: FleetAssumptions) -> pd.Series:
    """Totals across the months, with ratios recomputed (never averaged)."""
    summed = monthly[["working_days", "days_with_flight", "farm_flights", "ha_flown",
                      "days_all_drones_flew", "drone_days_used"]].sum()
    df = summed.to_frame().T
    df["max_drones_same_day"] = monthly["max_drones_same_day"].max()
    return _ratios(df, a).iloc[0]
