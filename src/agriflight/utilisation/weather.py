"""Daily weather loading and flyable-day rules.

Reads daily weather CSV files in the Visual Crossing layout (one file per farm
division, ``farm_division_id`` kept as text so ``1.10.1`` never becomes a
number) and applies explicit flyability thresholds.

Rules (all thresholds are required arguments):

* a farm-day is *flyable* when rain < ``max_rain_mm`` and wind < ``max_wind_kmh``;
* a farm-day with missing rain or wind is *unknown* (``pd.NA``), never flyable
  and never counted as zero rain;
* a calendar day is *fleet-flyable* when the share of farms with known weather
  that are flyable is at least ``fleet_min_share``; with no known farms it is
  unknown.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

REQUIRED_WEATHER_COLUMNS = ("farm_division_id", "datetime", "precip", "windspeed")
NUMERIC_WEATHER_COLUMNS = ("latitude", "longitude", "tempmax", "tempmin", "temp", "humidity",
                           "precip", "precipprob", "windspeed", "cloudcover")
TEXT_WEATHER_COLUMNS = ("division", "conditions")


class WeatherFormatError(ValueError):
    """A weather file cannot be read under the expected layout."""


@dataclass(frozen=True)
class FlyabilityRule:
    max_rain_mm: float
    max_wind_kmh: float
    fleet_min_share: float

    def __post_init__(self) -> None:
        if not self.max_rain_mm > 0 or not self.max_wind_kmh > 0:
            raise ValueError("max_rain_mm and max_wind_kmh must be positive")
        if not 0 < self.fleet_min_share <= 1:
            raise ValueError("fleet_min_share must be in (0, 1]")


def read_weather_csv(path: str | Path) -> pd.DataFrame:
    """Read one daily weather file; values stay text until explicitly parsed."""
    path = Path(path)
    try:
        raw = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise WeatherFormatError(f"{path.name}: not UTF-8 text") from exc
    except pd.errors.EmptyDataError as exc:
        raise WeatherFormatError(f"{path.name}: file is empty") from exc
    return parse_weather(raw, path.name)


def parse_weather(raw: pd.DataFrame, source_name: str) -> pd.DataFrame:
    """Parse an all-text weather table (columns as in the Visual Crossing layout).

    Used for single files and for the shareable ``weather_daily.csv`` (after renaming
    ``weather_code`` to ``farm_division_id`` and ``date`` to ``datetime``).
    """
    missing = [c for c in REQUIRED_WEATHER_COLUMNS if c not in raw.columns]
    if missing:
        raise WeatherFormatError(f"{source_name}: missing columns {missing}")

    out = pd.DataFrame({"farm_division_id": raw["farm_division_id"].str.strip()})
    out["date"] = pd.to_datetime(raw["datetime"].str.strip(), errors="coerce",
                                 format="%Y-%m-%d")
    for col in NUMERIC_WEATHER_COLUMNS:
        if col in raw.columns:
            out[col] = pd.to_numeric(raw[col].str.strip().replace("", None), errors="coerce")
    for col in TEXT_WEATHER_COLUMNS:
        if col in raw.columns:
            out[col] = raw[col].str.strip().replace("", pd.NA)
    out["source_file"] = source_name
    out["source_row"] = range(2, len(out) + 2)  # 1-based, after the header line
    return out


def load_weather_dir(folder: str | Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load every ``*.csv`` in ``folder``.

    Returns ``(weather, issues)``. Rows with an invalid date or blank unit ID
    are dropped and reported; duplicate (unit, date) rows keep the first
    occurrence and are reported. Nothing is filled in.
    """
    folder = Path(folder)
    files = sorted(folder.glob("*.csv"))
    if not files:
        raise FileNotFoundError(f"no weather CSV files in {folder}")
    return combine_weather([read_weather_csv(f) for f in files])


def combine_weather(frames: list[pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Concatenate parsed weather; drop and report invalid and duplicate unit-date rows."""
    weather = pd.concat(frames, ignore_index=True)

    issues: list[dict] = []
    bad = weather["date"].isna() | weather["farm_division_id"].isin(["", None])
    for (file, ), part in weather[bad].groupby(["source_file"]):
        issues.append({"source_file": file, "issue": "invalid date or blank unit id",
                       "rows": len(part)})
    weather = weather[~bad]

    dup = weather.duplicated(["farm_division_id", "date"], keep="first")
    for (file, ), part in weather[dup].groupby(["source_file"]):
        issues.append({"source_file": file, "issue": "duplicate unit-date (later row dropped)",
                       "rows": len(part)})
    weather = weather[~dup].sort_values(["farm_division_id", "date"]).reset_index(drop=True)
    return weather, pd.DataFrame(issues, columns=["source_file", "issue", "rows"])


def flag_flyable(weather: pd.DataFrame, rule: FlyabilityRule) -> pd.DataFrame:
    """Add a nullable boolean ``flyable`` column (NA when rain or wind is missing)."""
    out = weather.copy()
    known = out["precip"].notna() & out["windspeed"].notna()
    fly = (out["precip"] < rule.max_rain_mm) & (out["windspeed"] < rule.max_wind_kmh)
    flyable = pd.Series(pd.NA, index=out.index, dtype="boolean")
    flyable[known] = fly[known]
    out["flyable"] = flyable
    return out


def daily_fleet_flyability(flagged: pd.DataFrame, rule: FlyabilityRule,
                           start: str | pd.Timestamp, end: str | pd.Timestamp) -> pd.DataFrame:
    """One row per calendar day in [start, end] with fleet-level flyability.

    Working day = Monday to Friday (public holidays are not modelled).
    """
    days = pd.DataFrame({"date": pd.date_range(pd.Timestamp(start), pd.Timestamp(end), freq="D")})
    days["month"] = days["date"].dt.to_period("M").dt.to_timestamp()
    days["is_working_day"] = days["date"].dt.day_of_week < 5

    known = flagged[flagged["flyable"].notna()].copy()
    known["flyable_int"] = known["flyable"].astype(bool).astype(int)
    per_day = known.groupby("date").agg(
        farms_with_weather=("farm_division_id", "nunique"),
        farms_flyable=("flyable_int", "sum"),
    ).reset_index()
    days = days.merge(per_day, on="date", how="left")
    days["farms_with_weather"] = days["farms_with_weather"].fillna(0).astype(int)
    days["farms_flyable"] = days["farms_flyable"].fillna(0).astype(int)
    share = days["farms_flyable"] / days["farms_with_weather"].where(days["farms_with_weather"] > 0)
    days["share_farms_flyable"] = share
    fleet = pd.Series(pd.NA, index=days.index, dtype="boolean")
    has = share.notna()
    fleet[has] = share[has] >= rule.fleet_min_share
    days["fleet_flyable"] = fleet
    return days


def monthly_flyable_summary(daily: pd.DataFrame) -> pd.DataFrame:
    """Monthly counts of flyable, non-flyable and weather-unknown working days."""
    work = daily[daily["is_working_day"]]
    fly = work["fleet_flyable"]
    grouped = pd.DataFrame({
        "month": work["month"],
        "flyable": fly.fillna(False).astype(bool),
        "not_flyable": (~fly.fillna(True)).astype(bool),
        "unknown": fly.isna(),
    })
    out = grouped.groupby("month").agg(
        working_days=("flyable", "size"),
        flyable_working_days=("flyable", "sum"),
        non_flyable_working_days=("not_flyable", "sum"),
        working_days_no_weather=("unknown", "sum"),
    ).reset_index()
    cal = daily.groupby("month").size().rename("calendar_days").reset_index()
    out = cal.merge(out, on="month", how="left").fillna(0)
    for col in ("working_days", "flyable_working_days", "non_flyable_working_days",
                "working_days_no_weather"):
        out[col] = out[col].astype(int)
    known = out["flyable_working_days"] + out["non_flyable_working_days"]
    out["share_working_days_flyable"] = out["flyable_working_days"] / known.where(known > 0)
    return out
