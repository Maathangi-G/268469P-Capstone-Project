"""Plan-vs-actual slippage and a transparent weather reason rule.

Each record is one unit that had a planned (or tracker-scheduled) date and,
if flown, a completed date. Slip = completed - planned, in days.

The *likely reason* is a rule, not a learned model; it says whether weather on
the planned date is a plausible explanation. Thresholds are required inputs.
Differences from the 1 December workbook formulas (deliberate, to keep missing
weather distinct from dry weather):

* a late flight whose planned-date rain is missing is "weather data not
  available" (the workbook treated a blank as 0 mm);
* an early flight with no weather for the planned date is reported as such
  instead of "operational".
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

NOT_IN_PLAN = "Not in plan"
NOT_COMPLETED = "Not completed"
ON_PLAN = "On plan"
DONE_EARLIER = "Done earlier"
DONE_LATER = "Done later"
STATUSES = (ON_PLAN, DONE_EARLIER, DONE_LATER, NOT_IN_PLAN, NOT_COMPLETED)

R_HEAVY = "Weather - heavy rain/wind on planned date"
R_POSSIBLE = "Possibly weather - light/moderate rain"
R_NOT_WEATHER = "Not weather - operational reschedule"
R_NO_WEATHER = "Weather data not available"
R_EARLY_RAIN = "Moved earlier - heavy rain on planned date"
R_EARLY_OPS = "Moved earlier - operational"
R_ADDED = "Added after plan was made"
R_NONE = "-"


@dataclass(frozen=True)
class SlipThresholds:
    heavy_rain_mm: float
    light_rain_mm: float
    high_wind_kmh: float

    def __post_init__(self) -> None:
        if not 0 < self.light_rain_mm < self.heavy_rain_mm:
            raise ValueError("require 0 < light_rain_mm < heavy_rain_mm")
        if not self.high_wind_kmh > 0:
            raise ValueError("high_wind_kmh must be positive")


def slip_status(planned, completed) -> str:
    if pd.isna(planned):
        return NOT_IN_PLAN
    if pd.isna(completed):
        return NOT_COMPLETED
    days = (pd.Timestamp(completed).normalize() - pd.Timestamp(planned).normalize()).days
    return ON_PLAN if days == 0 else DONE_EARLIER if days < 0 else DONE_LATER


def likely_reason(status: str, rain_mm, wind_kmh, t: SlipThresholds) -> str:
    rain_known = not pd.isna(rain_mm)
    wind_known = not pd.isna(wind_kmh)
    if status == DONE_LATER:
        if (rain_known and rain_mm >= t.heavy_rain_mm) or (wind_known and wind_kmh >= t.high_wind_kmh):
            return R_HEAVY
        if not rain_known:
            return R_NO_WEATHER
        return R_POSSIBLE if rain_mm >= t.light_rain_mm else R_NOT_WEATHER
    if status == DONE_EARLIER:
        if not rain_known:
            return R_NO_WEATHER
        return R_EARLY_RAIN if rain_mm >= t.heavy_rain_mm else R_EARLY_OPS
    if status == NOT_IN_PLAN:
        return R_ADDED
    return R_NONE


def plan_vs_actual(records: pd.DataFrame, weather: pd.DataFrame, t: SlipThresholds,
                   weather_key: str = "farm_division_id") -> pd.DataFrame:
    """Add slip, status, planned/completed-date weather and likely reason.

    ``records`` needs ``unit_id``, ``weather_location``, ``planned_date`` and
    ``completed_date``. ``weather`` is the output of ``load_weather_dir``;
    ``weather_location`` is matched to its ``weather_key`` column (by default
    ``farm_division_id``). A blank weather location means no weather.
    """
    need = ["unit_id", "weather_location", "planned_date", "completed_date"]
    missing = [c for c in need if c not in records.columns]
    if missing:
        raise ValueError(f"plan records missing columns {missing}")
    df = records.copy()
    for col in ("planned_date", "completed_date"):
        df[col] = pd.to_datetime(df[col], errors="coerce").dt.normalize()
    df["weather_location"] = df["weather_location"].astype("string").str.strip().replace("", pd.NA)

    w = weather[[weather_key, "date", "precip", "windspeed"]].rename(
        columns={weather_key: "weather_location"})
    planned = w.rename(columns={"date": "planned_date", "precip": "rain_planned_mm",
                                "windspeed": "wind_planned_kmh"})
    done = w[["weather_location", "date", "precip"]].rename(columns={
        "date": "completed_date", "precip": "rain_completed_mm"})
    df = df.merge(planned, on=["weather_location", "planned_date"], how="left")
    df = df.merge(done, on=["weather_location", "completed_date"], how="left")

    df["slip_days"] = (df["completed_date"] - df["planned_date"]).dt.days
    df["status"] = [slip_status(p, c) for p, c in zip(df["planned_date"], df["completed_date"])]
    df["likely_reason"] = [likely_reason(s, r, w_, t) for s, r, w_ in
                           zip(df["status"], df["rain_planned_mm"], df["wind_planned_kmh"])]
    return df


def status_summary(pva: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """Counts by status and reason, and the on-plan rate among planned-or-added flights.

    On-plan rate = on plan / (on plan + earlier + later + not in plan), as in the workbook;
    not-completed records are excluded from the denominator.
    """
    counts = (pva.groupby(["status", "likely_reason"]).size().rename("records").reset_index()
              .sort_values(["status", "records"], ascending=[True, False]))
    flown = pva["status"].isin([ON_PLAN, DONE_EARLIER, DONE_LATER, NOT_IN_PLAN])
    rate = float((pva["status"] == ON_PLAN).sum() / flown.sum()) if flown.any() else float("nan")
    return counts.reset_index(drop=True), rate
