"""Modelling table for late-flight prediction.

One row per planned flight that has both a planned and a completed date
(rows "not in plan" or not completed are excluded). Target: ``late`` = the
flight was completed after its planned date.

Only information available on the planned date is used. The completed date is
used for the target and nothing else (``FEATURES`` never refers to it).
Weather is the recorded daily weather of the planned date. That is the best
available proxy for what a planner would see that morning; it is not a
forecast. Missing weather stays missing (NaN) and gets an explicit indicator;
it is never filled with 0.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

WEATHER_FEATURES = ["precip", "precipprob", "windspeed", "humidity", "cloudcover"]
VEHICLE_CATEGORIES = ("4WD evidence", "standard vehicle evidence")
FEATURES = (
    WEATHER_FEATURES
    + ["prev3_rain_mm", "month", "weekday", "area_ha", "zone_far", "road_km_one_way",
       "travel_h_one_way", "group_size"]
    + [f"vehicle_{c.split()[0].lower()}_evidence" for c in VEHICLE_CATEGORIES]
    + ["weather_missing", "prev3_rain_missing", "location_missing"]
)
TARGET = "late"
PREV_DAYS = 3


def _weather_by_code(weather: pd.DataFrame) -> pd.DataFrame:
    w = weather.copy()
    w["date"] = pd.to_datetime(w["date"]).dt.normalize()
    for col in WEATHER_FEATURES:
        w[col] = pd.to_numeric(w[col], errors="coerce")
    return w.drop_duplicates(["weather_code", "date"], keep="first")


def previous_rain(weather: pd.DataFrame, codes: pd.Series, dates: pd.Series, days: int = PREV_DAYS) -> pd.Series:
    """Rain summed over the ``days`` days before each date; NaN unless every day is known."""
    w = _weather_by_code(weather).set_index(["weather_code", "date"])["precip"]
    out = []
    for code, day in zip(codes, dates):
        if pd.isna(code) or pd.isna(day):
            out.append(np.nan)
            continue
        vals = [w.get((code, day - pd.Timedelta(days=k)), np.nan) for k in range(1, days + 1)]
        out.append(float(np.sum(vals)) if not any(pd.isna(v) for v in vals) else np.nan)
    return pd.Series(out, index=codes.index, dtype="float64")


def build_table(plan_vs_actual: pd.DataFrame, farms: pd.DataFrame, weather: pd.DataFrame,
                plan_source: str) -> pd.DataFrame:
    """Rows of one plan source with both dates; target, features and identifiers."""
    p = plan_vs_actual[plan_vs_actual["plan_source"] == plan_source].copy()
    p["planned_date"] = pd.to_datetime(p["planned_date"].replace("", np.nan), errors="coerce").dt.normalize()
    p["completed_date"] = pd.to_datetime(p["completed_date"].replace("", np.nan), errors="coerce").dt.normalize()
    p = p.dropna(subset=["planned_date", "completed_date"]).reset_index(drop=True)

    f = farms.copy()
    f["weather_code"] = f["weather_code"].replace("", np.nan)
    f["group_code"] = f["group_code"].replace("", np.nan)
    sizes = f.dropna(subset=["group_code"]).groupby("group_code").size()
    f["group_size"] = f["group_code"].map(sizes).astype("float64")
    for col in ("area_ha", "road_km_one_way", "travel_h_one_way"):
        f[col] = pd.to_numeric(f[col], errors="coerce")
    zone = f["zone"].replace("", np.nan)
    f["zone_far"] = np.where(zone.isna(), np.nan, (zone == "Far").astype(float))
    for c in VEHICLE_CATEGORIES:
        f[f"vehicle_{c.split()[0].lower()}_evidence"] = (f["vehicle_suitability"] == c).astype(float)
    keep = ["farm_code", "weather_code", "area_ha", "zone_far", "road_km_one_way", "travel_h_one_way",
            "group_size"] + [f"vehicle_{c.split()[0].lower()}_evidence" for c in VEHICLE_CATEGORIES]
    t = p.merge(f[keep], on="farm_code", how="left", validate="many_to_one")

    w = _weather_by_code(weather)[["weather_code", "date"] + WEATHER_FEATURES]
    t = t.merge(w.rename(columns={"date": "planned_date"}), on=["weather_code", "planned_date"], how="left")
    t["prev3_rain_mm"] = previous_rain(weather, t["weather_code"], t["planned_date"])
    t["month"] = t["planned_date"].dt.month.astype("float64")
    t["weekday"] = t["planned_date"].dt.day_of_week.astype("float64")
    t["weather_missing"] = t[["precip", "windspeed"]].isna().any(axis=1).astype(float)
    t["prev3_rain_missing"] = t["prev3_rain_mm"].isna().astype(float)
    t["location_missing"] = t["road_km_one_way"].isna().astype(float)
    t[TARGET] = (t["completed_date"] > t["planned_date"]).astype(int)
    t = t.sort_values(["planned_date", "farm_code"], kind="mergesort").reset_index(drop=True)
    return t[["farm_code", "planned_date", "completed_date", TARGET] + FEATURES]
