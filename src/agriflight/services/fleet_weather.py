"""Read-only summaries for the dashboard's "Fleet & weather" tab.

Everything is computed from the anonymised ``data/shareable/`` files with the
existing utilisation functions, or read from result files that the scripts write
to ``reports/`` (git-ignored). When a result file is absent the caller is told so;
nothing is recomputed silently or filled in.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from agriflight.utilisation import (FleetAssumptions, FlyabilityRule, SlipThresholds, combine_weather,
                                    daily_fleet_flyability, flag_flyable, monthly_flyable_summary,
                                    monthly_utilisation, parse_weather, period_totals, plan_vs_actual,
                                    prepare_flights, status_summary)

PLAN_SOURCES = ("plan", "tracker")
PREDICTION_FILE = Path("prediction") / "summary.csv"
NOVEMBER_DIR = Path("scheduling_nov2026")
NOVEMBER_FILE = NOVEMBER_DIR / "comparison.csv"
FLEETS = {"nov2026": "2 crews x 3 drones", "nov2026_2drones": "2 crews x 2 drones",
          "nov2026_3teams": "3 crews x 3 drones (sensitivity)"}
PLANS = {"MANUAL": "Recorded plan", "Rule baseline": "Rule baseline", "CP-SAT month": "CP-SAT month",
         "CP-SAT weekly": "CP-SAT weekly"}
NOVEMBER_METRICS = {           # comparison.csv row -> dashboard column
    "jobs scheduled": "Jobs scheduled", "jobs before window start (hard)": "Jobs before window start",
    "jobs inside their window": "Jobs in window", "jobs after window end (soft, late)": "Late jobs",
    "lateness days (sum)": "Lateness days", "drone-days used": "Drone-days", "road km": "Road km",
    "travel hours": "Travel h", "constraint breaches listed": "Breaches"}
BREACH_LABELS = {"exceeds_working_day": "routes over the 10 h day", "resource_shared": "crew or drone used twice",
                 "missing_travel_leg": "missing travel legs", "before_window_start": "flown before window start",
                 "resource_not_available": "resource not available"}


def read_shareable(folder: Path, plan_source: str):
    """Flights, weather, weather issues and plan records of one plan source from data/shareable/."""
    def csv(name: str) -> pd.DataFrame:
        return pd.read_csv(Path(folder) / name, dtype=str, keep_default_na=False, encoding="utf-8")

    flights = csv("flights.csv").rename(columns={"drone_code": "drone_id", "farm_code": "unit_id"})
    raw_w = csv("weather_daily.csv").rename(columns={"weather_code": "farm_division_id", "date": "datetime"})
    weather, weather_issues = combine_weather([parse_weather(raw_w, "weather_daily.csv")])
    farms = csv("farms.csv")[["farm_code", "weather_code"]]
    pva = csv("plan_vs_actual.csv")
    pva = pva[pva["plan_source"] == plan_source].merge(farms, on="farm_code", how="left")
    records = pva.rename(columns={"farm_code": "unit_id", "weather_code": "weather_location"})
    return flights, weather, weather_issues, records


@dataclass
class FleetWeather:
    period: tuple[str, str]
    monthly: pd.DataFrame          # utilisation and flyable working days, one row per month
    totals: pd.Series
    status: dict[str, pd.DataFrame]       # plan source -> status / likely-reason counts
    on_plan_rate: dict[str, float]
    flight_issues: int


def fleet_weather(shareable_dir: Path, assumptions_file: Path) -> FleetWeather:
    """Monthly utilisation, flyable days and plan-vs-actual status for both plan sources."""
    cfg = json.loads(Path(assumptions_file).read_text(encoding="utf-8"))
    start, end = cfg["period"]["start"], cfg["period"]["end"]
    fleet, rule = FleetAssumptions(**cfg["fleet"]), FlyabilityRule(**cfg["flyability"])
    slip = SlipThresholds(**cfg["slippage"])
    status, rates = {}, {}
    for source in PLAN_SOURCES:
        raw_flights, weather, _, records = read_shareable(shareable_dir, source)
        counts, rate = status_summary(plan_vs_actual(records, weather, slip, weather_key="farm_division_id"))
        status[source], rates[source] = counts, rate
    flights, issues = prepare_flights(raw_flights)
    monthly = monthly_utilisation(flights, fleet, start, end)
    flyable = monthly_flyable_summary(daily_fleet_flyability(flag_flyable(weather, rule), rule, start, end))
    table = monthly.merge(flyable[["month", "flyable_working_days", "non_flyable_working_days",
                                   "working_days_no_weather", "share_working_days_flyable"]],
                          on="month", how="left")
    table["month"] = pd.to_datetime(table["month"]).dt.strftime("%Y-%m")
    return FleetWeather((start, end), table, period_totals(monthly, fleet), status, rates, len(issues))


def month_view(fw: FleetWeather) -> pd.DataFrame:
    """The monthly table with readable column names."""
    cols = {"month": "Month", "working_days": "Working days", "flyable_working_days": "Flyable working days",
            "days_with_flight": "Days with a flight", "farm_flights": "Farm flights", "ha_flown": "Hectares flown",
            "drone_days_used": "Drone-days used", "max_drones_same_day": "Most drones on one day",
            "fleet_utilisation": "Fleet utilisation", "drones_needed_per_working_day": "Drones needed per working day"}
    return fw.monthly[list(cols)].rename(columns=cols)


def read_result(reports_dir: Path, relative: Path) -> pd.DataFrame | None:
    """A result table written by a script to reports/, or None if it has not been produced here."""
    path = Path(reports_dir) / relative
    return pd.read_csv(path, encoding="utf-8") if path.exists() else None


def prediction_view(summary: pd.DataFrame) -> pd.DataFrame:
    """Primary and sensitivity late-flight results: PR-AUC with the date-level interval, ROC-AUC, F1."""
    s = summary.copy()
    s["PR-AUC 95% CI by date"] = (s["pr_auc_ci_low_by_date"].map("{:.3f}".format) + "-"
                                  + s["pr_auc_ci_high_by_date"].map("{:.3f}".format))
    view = s[["plan_source", "late_definition", "analysis", "model", "pr_auc", "PR-AUC 95% CI by date", "roc_auc",
              "f1_late", "recall_late", "precision_late"]]
    return view.rename(columns={"plan_source": "Plan source", "late_definition": "Late definition",
                                "analysis": "Analysis", "model": "Model", "pr_auc": "PR-AUC", "roc_auc": "ROC-AUC",
                                "f1_late": "F1 (late)", "recall_late": "Recall (late)",
                                "precision_late": "Precision (late)"}).round(3)


def _short_status(plan: str, status: str) -> str:
    if plan == "MANUAL":
        return "recorded flights (stop order reconstructed)"
    if plan == "Rule baseline":
        return "rule baseline"
    if "REJECTED" in status:
        return "rejected by the checker"
    if "no_solution" in status or "no_result" in status:
        return "no schedule within the limits"
    if "feasible_optimality_not_established" in status:
        return "feasible, optimality not established"
    if "optimal_for_stated_model" in status:
        return "optimal for the stated model"
    return status


def _breaches(text: str) -> str:
    """'exceeds_working_day 6, resource_shared 2' -> '6 routes over the 10 h day; 2 crew or drone used twice'."""
    if text in ("", "none"):
        return text
    parts = []
    for item in text.split(", "):
        kind, _, n = item.rpartition(" ")
        parts.append(f"{n} {BREACH_LABELS.get(kind, kind)}")
    return "; ".join(parts)


def breach_count(view: pd.DataFrame, plan: str, kind: str) -> int:
    """Largest count of one breach label for a plan across fleets (0 if never listed)."""
    label = BREACH_LABELS[kind]
    found = view.loc[view["Plan"] == plan, "Breaches"].str.extract(rf"(\d+) {re.escape(label)}")[0].dropna()
    return int(found.astype(int).max()) if len(found) else 0


def november_notes(view: pd.DataFrame, matches: pd.DataFrame) -> list[str]:
    """Plain statements for the dashboard, derived from the result files (not hard-coded results)."""
    notes = []
    if len(matches):
        same = int(matches["Same as baseline"].sum())
        notes.append(f"CP-SAT returned the rule baseline's plan in {same} of the {len(matches)} cases where it found "
                     "one (same day, crew-drone pair and stop order for every job)."
                     if same else "No CP-SAT plan equals the rule baseline's plan.")
    else:
        notes.append("CP-SAT itineraries are not available here, so whether CP-SAT changed the baseline's plan "
                     "cannot be checked.")
    none = view[(view["Plan"].str.startswith("CP-SAT")) & (view["Jobs scheduled"] == "")]
    for r in none.itertuples():
        notes.append(f"{r.Plan}, {r.Fleet}: {r.Status}.")
    long_days = breach_count(view, "Recorded plan", "exceeds_working_day")
    notes.append("The travel comparison is not like-for-like: the recorded plan includes long days"
                 + (f" ({long_days} routes over the 10 h working day, probably overnight trips)" if long_days else "")
                 + ", which the models may not plan, and its stop order is reconstructed.")
    notes.append("No optimisation advantage, travel saving or cost saving is claimed; cost is unknown (no rates).")
    return notes


def november_view(comparison: pd.DataFrame) -> pd.DataFrame:
    """One row per fleet and plan from the stage-8a ``comparison.csv`` (metrics as rows, ``plan [scenario]`` columns).

    Raises ``ValueError`` for a file in another layout rather than guessing.
    """
    c = comparison.set_index(comparison.columns[0])
    missing = [m for m in ["method / status", *NOVEMBER_METRICS] if m not in c.index]
    if missing:
        raise ValueError(f"comparison.csv is not in the expected layout; missing rows: {missing}")
    rows = []
    for col in c.columns:
        m = re.fullmatch(r"(.+) \[(.+)\]", str(col))
        if not m or m.group(1) not in PLANS:
            raise ValueError(f"unexpected column in comparison.csv: {col!r}")
        plan, scenario = m.groups()
        cell = c[col].fillna("")
        status = str(cell["method / status"])
        row = {"Fleet": FLEETS.get(scenario, scenario), "Plan": PLANS[plan], "Status": _short_status(plan, status)}
        has_plan = str(cell["jobs scheduled"]).strip() != ""
        row.update({label: (str(cell[key]) if has_plan else "") for key, label in NOVEMBER_METRICS.items()})
        row["Breaches"] = _breaches(row["Breaches"])
        rows.append(row)
    return pd.DataFrame(rows)


def _jobs(path: Path) -> pd.DataFrame:
    t = pd.read_csv(path, encoding="utf-8")
    return t[t["location_id"] != "BASE"].set_index("location_id")[["day", "bundle_id", "seq"]].sort_index()


def cp_sat_matches_baseline(reports_dir: Path) -> pd.DataFrame:
    """For each saved CP-SAT itinerary: is every job on the same day, crew-drone pair and stop as the baseline?

    Only fleets whose itineraries were written are listed; nothing is assumed for the others.
    """
    folder = Path(reports_dir) / NOVEMBER_DIR
    rows = []
    for scenario, fleet in FLEETS.items():
        base = folder / f"{scenario}_rule_baseline_itinerary.csv"
        for plan, stem in (("CP-SAT month", "cp_sat_month"), ("CP-SAT weekly", "cp_sat_weekly")):
            other = folder / f"{scenario}_{stem}_itinerary.csv"
            if base.exists() and other.exists():
                b, o = _jobs(base), _jobs(other)
                rows.append({"Fleet": fleet, "Plan": plan, "Jobs": len(o),
                             "Same as baseline": bool(b.index.equals(o.index) and b.equals(o))})
    return pd.DataFrame(rows, columns=["Fleet", "Plan", "Jobs", "Same as baseline"])
