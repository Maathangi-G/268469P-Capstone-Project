"""Run the drone utilisation, flyable-day and plan-vs-actual analysis.

Usage (from the repository root, with the virtual environment active):

    python scripts/run_utilisation.py --workbook <analysis.xlsx> --weather-dir <folder>
        --assumptions examples/utilisation/assumptions_example.json

The workbook is the private drone-utilisation analysis workbook; only its
value columns (dates, unit names, areas, drones, weather locations) are read,
never its formulas. Outputs are CSV files written to
..\\Analysis_Private\\utilisation_v0_1 by default; the script refuses to write
inside the repository. Requires ``openpyxl`` to read the workbook.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

from agriflight.utilisation import (
    FleetAssumptions, FlyabilityRule, SlipThresholds, daily_fleet, daily_fleet_flyability,
    drone_day_log, flag_flyable, load_weather_dir, monthly_flyable_summary, monthly_utilisation,
    period_totals, plan_vs_actual, prepare_flights, status_summary,
)

REPO = Path(__file__).resolve().parents[1]
DEFAULT_OUT = REPO.parent / "Analysis_Private" / "utilisation_v0_1"
WEATHER_FILE_SUFFIX = re.compile(r"_weather_\d{4}\.csv$")
HEADER_ROW = 3  # 0-based: titles occupy rows 1-3, headers on row 4
FLIGHT_SHEET = ("Flight_Log", {"Completed date": "flight_date", "Farm": "unit_id",
                               "Area (ha) – processing file": "area_ha", "Drone": "drone_id",
                               "Weather location": "weather_location"})
PLAN_SHEETS = {
    "tracker": ("Sched_vs_Complete", {"Farm": "unit_id", "Tracker scheduled date": "planned_date",
                                      "Completed date": "completed_date",
                                      "Weather location": "weather_location"}),
    "plan": ("Plan_vs_Actual", {"Farm": "unit_id", "Planned date": "planned_date",
                                "Completed date": "completed_date",
                                "Weather location": "weather_location"}),
}


def read_sheet(workbook: Path, sheet: str, columns: dict[str, str]) -> pd.DataFrame:
    df = pd.read_excel(workbook, sheet_name=sheet, header=HEADER_ROW, dtype=object)
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise SystemExit(f"{sheet}: missing columns {missing}")
    df = df[list(columns)].rename(columns=columns)
    return df.dropna(how="all").reset_index(drop=True)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--workbook", type=Path, required=True)
    p.add_argument("--weather-dir", type=Path, required=True)
    p.add_argument("--assumptions", type=Path, required=True)
    p.add_argument("--plan-source", choices=sorted(PLAN_SHEETS), default="tracker")
    p.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    args = p.parse_args(argv)

    out = args.output_dir.resolve()
    if out == REPO or REPO in out.parents:
        print("Refusing to write outputs inside the repository.", file=sys.stderr)
        return 2
    cfg = json.loads(args.assumptions.read_text(encoding="utf-8"))
    start, end = cfg["period"]["start"], cfg["period"]["end"]
    fleet = FleetAssumptions(**cfg["fleet"])
    rule = FlyabilityRule(**cfg["flyability"])
    slip = SlipThresholds(**cfg["slippage"])

    flights, flight_issues = prepare_flights(read_sheet(args.workbook, *FLIGHT_SHEET))
    weather, weather_issues = load_weather_dir(args.weather_dir)
    # The workbook names a weather location by its file stem, e.g. "<id>_<name>".
    weather["file_location"] = weather["source_file"].str.replace(WEATHER_FILE_SUFFIX, "", regex=True)
    flagged = flag_flyable(weather, rule)

    monthly = monthly_utilisation(flights, fleet, start, end)
    totals = period_totals(monthly, fleet)
    daily = daily_fleet_flyability(flagged, rule, start, end).merge(
        daily_fleet(flights, fleet, start, end)[["date", "drones_flying", "flights", "ha_flown"]],
        on="date", how="left")
    flyable = monthly_flyable_summary(daily)
    pva = plan_vs_actual(read_sheet(args.workbook, *PLAN_SHEETS[args.plan_source]), weather, slip,
                         weather_key="file_location")
    counts, on_plan_rate = status_summary(pva)

    out.mkdir(parents=True, exist_ok=True)
    outputs = {
        "monthly_utilisation.csv": monthly, "period_totals.csv": totals.to_frame("value"),
        "drone_day_log.csv": drone_day_log(flights, fleet), "daily_fleet_weather.csv": daily,
        "monthly_flyable_days.csv": flyable, f"plan_vs_actual_{args.plan_source}.csv": pva,
        f"slip_reasons_{args.plan_source}.csv": counts, "flight_issues.csv": flight_issues,
        "weather_issues.csv": weather_issues,
    }
    for name, frame in outputs.items():
        frame.to_csv(out / name, index=name == "period_totals.csv")

    print(f"Flights used: {len(flights)} (issues: {len(flight_issues)}); "
          f"weather units: {weather['farm_division_id'].nunique()}")
    print(f"Period {start}..{end}: {totals['ha_flown']:.0f} ha flown, fleet utilisation "
          f"{totals['fleet_utilisation']:.1%}, drones needed per working day "
          f"{totals['drones_needed_per_working_day']:.2f}")
    print(f"On-plan rate ({args.plan_source}): {on_plan_rate:.1%}")
    print(f"Outputs written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
