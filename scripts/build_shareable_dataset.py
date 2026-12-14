"""Build the anonymised shareable dataset in data/shareable/.

Usage (repository root, virtual environment active, openpyxl installed):

    python scripts/build_shareable_dataset.py

Reads (read-only, never copied into the repository):
  ..\\Dataset\\Drone_schedule\\Drone_Utilisation_Analysis_Nov2026_v7.xlsx
  ..\\Dataset\\Drone_schedule\\division_weather_2026_updated\\*.csv

Writes the coded CSV files to data/shareable/ (README.md there is maintained by
hand) and the real-name-to-code key, plus the tie-break salt, ONLY to
..\\Analysis_Private\\shareable_key\\. Rules are in ``agriflight.shareable``.
No network access.
"""

from __future__ import annotations

import argparse
import re
import secrets
import sys
from pathlib import Path

import openpyxl
import pandas as pd

from agriflight import shareable as sh

REPO = Path(__file__).resolve().parents[1]
SOURCE_DIR = REPO.parent / "Dataset" / "Drone_schedule"
DEFAULT_WORKBOOK = SOURCE_DIR / "Drone_Utilisation_Analysis_Nov2026_v7.xlsx"
DEFAULT_WEATHER = SOURCE_DIR / "division_weather_2026_updated"
DEFAULT_OUT = REPO / "data" / "shareable"
DEFAULT_KEY = REPO.parent / "Analysis_Private" / "shareable_key"
HEADER_ROW = 3
WEATHER_SUFFIX = re.compile(r"_weather_\d{4}\.csv$")
WEATHER_COLUMNS = ["precip", "precipprob", "windspeed", "temp", "tempmax", "tempmin",
                   "humidity", "cloudcover", "conditions"]
SCHEDULE_SECTIONS = {"A.": "nov_replay_2_drones", "B.": "nov_replay_3_drones", "C.": "dec_plan_2_drones"}
DRAFT = "draft_not_dispatch_authorisation"
GROUP_RE = re.compile(r"^G\d+$")


def sheet(workbook: Path, name: str) -> pd.DataFrame:
    df = pd.read_excel(workbook, sheet_name=name, header=HEADER_ROW, dtype=object)
    return df.dropna(how="all").reset_index(drop=True)


def assumption(rows: list[tuple], prefix: str) -> float:
    for r in rows:
        if r and isinstance(r[0], str) and r[0].startswith(prefix):
            return float(r[1])
    raise SystemExit(f"Assumptions: no row starting with {prefix!r}")


def iso(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)) or value is pd.NaT:
        return ""
    if isinstance(value, str):
        return value.strip()
    return pd.Timestamp(value).strftime("%Y-%m-%d")


def code_order(code: str) -> tuple[int, str]:
    """Farm A..Z before Farm AA (length first, then letters)."""
    return len(code), code


def load_or_create_salt(key_dir: Path) -> str:
    path = key_dir / "tie_break_salt.txt"
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    salt = secrets.token_hex(16)
    path.write_text(salt + "\n", encoding="utf-8")
    return salt


def base_town(rows: list[tuple]) -> str:
    """The base town named in the 'Base latitude (<town>)' label, to be redacted from free text."""
    for r in rows:
        if r and isinstance(r[0], str) and r[0].startswith("Base latitude"):
            m = re.search(r"\(([^)]+)\)", r[0])
            return m.group(1).strip() if m else ""
    return ""


def schedule_rows(workbook: Path, redact_terms: list[str]) -> pd.DataFrame:
    ws = openpyxl.load_workbook(workbook, data_only=True, read_only=True)["Group_Schedule"]
    out, scenario = [], None
    for r in ws.iter_rows(values_only=True):
        first = r[0] if r else None
        if isinstance(first, str):
            for tag, name in SCHEDULE_SECTIONS.items():
                if first.startswith(tag):
                    scenario = name
        if scenario and isinstance(first, str) and GROUP_RE.match(first):
            start, end = r[7], r[8]
            placed = start is not None and not isinstance(start, str)
            not_placed_text = next((v for v in (start, r[10]) if isinstance(v, str)), "not placed")
            out.append({
                "scenario": scenario, "group_code": first, "trip_type": r[1], "drone_days": r[2],
                "area_ha": r[3], "cadence_due_date": iso(r[4]), "window_start": iso(r[5]),
                "window_end": iso(r[6]), "scheduled_start": iso(start) if placed else "",
                "scheduled_end": iso(end) if placed else "",
                "placement": "placed" if placed else not_placed_text.strip(),
                "days_vs_due": int(r[9]) if placed and r[9] is not None else "",
                "within_window": r[10] if placed else "",
                "days_passed_over_and_why": sh.redact(r[11] or "", redact_terms), "plan_status": DRAFT})
    return pd.DataFrame(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Build the anonymised shareable dataset.")
    p.add_argument("--workbook", type=Path, default=DEFAULT_WORKBOOK)
    p.add_argument("--weather-dir", type=Path, default=DEFAULT_WEATHER)
    p.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    p.add_argument("--key-dir", type=Path, default=DEFAULT_KEY)
    args = p.parse_args(argv)
    try:
        key_dir = sh.check_key_location(args.key_dir, REPO)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    out = args.output_dir.resolve()
    if key_dir == out or out in key_dir.parents or key_dir in out.parents:
        print("ERROR: key folder and output folder must be separate", file=sys.stderr)
        return 2
    key_dir.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    salt = load_or_create_salt(key_dir)

    wb = args.workbook
    a_rows = list(openpyxl.load_workbook(wb, data_only=True, read_only=True)["Assumptions"].iter_rows(values_only=True))
    base_lat, base_lon = assumption(a_rows, "Base latitude"), assumption(a_rows, "Base longitude")
    factor, speed = assumption(a_rows, "Road distance factor"), assumption(a_rows, "Average road speed")
    redact_terms = [t for t in [base_town(a_rows)] if t]

    flog = sheet(wb, "Flight_Log")
    flog = flog[pd.to_datetime(flog["Completed date"], errors="coerce").notna()].reset_index(drop=True)
    flog["date"] = pd.to_datetime(flog["Completed date"]).dt.normalize()
    locs = sheet(wb, "Farm_Locations")
    locs = locs[locs["Farm"].notna() & locs["Group"].astype(str).str.match(GROUP_RE)].reset_index(drop=True)
    svc, pva = sheet(wb, "Sched_vs_Complete"), sheet(wb, "Plan_vs_Actual")
    svc, pva = svc[svc["Farm"].notna()], pva[pva["Farm"].notna()]

    # --- codes -------------------------------------------------------------------------------
    first_flight = flog.groupby("Farm")["date"].min().to_dict()
    all_farms = set(first_flight) | set(locs["Farm"]) | set(svc["Farm"]) | set(pva["Farm"])
    never_flown = all_farms - set(first_flight)
    if never_flown:
        raise SystemExit(f"{len(never_flown)} farm(s) have no flight; codes are ordered by first flight")
    farm_codes = sh.assign_codes(first_flight, salt, sh.farm_code)
    drones = flog[flog["Drone"] != "Not recorded"].groupby("Drone")["date"].min().to_dict()
    drone_codes = sh.assign_codes(drones, salt, sh.drone_code) | {"Not recorded": sh.NOT_RECORDED}
    pilots = flog[flog["Pilot"].notna()].groupby("Pilot")["date"].min().to_dict()
    pilot_codes = sh.assign_codes(pilots, salt, sh.pilot_code)

    farm_weather: dict[str, str] = {}
    for df, col in ((locs, "Weather location"), (svc, "Weather location"), (pva, "Weather location")):
        for farm, loc in zip(df["Farm"], df[col]):
            if isinstance(loc, str) and loc.strip():
                if farm_weather.setdefault(farm, loc.strip()) != loc.strip():
                    raise SystemExit("a farm has more than one weather location")
    stems = {WEATHER_SUFFIX.sub("", f.name): f for f in sorted(args.weather_dir.glob("*.csv"))}
    # Weather codes follow farm-code order, so they do not follow file names.
    used = list(dict.fromkeys(farm_weather[f] for f in sorted(farm_weather, key=lambda f: code_order(farm_codes[f]))))
    missing = [s for s in used if s not in stems]
    if missing:
        raise SystemExit(f"{len(missing)} weather location(s) have no file")
    weather_codes = {s: sh.weather_code(i) for i, s in enumerate(used)}

    # --- farms.csv and travel ----------------------------------------------------------------
    loc_by = locs.set_index("Farm")
    farm_rows, exact = [], {}
    for farm, code in sorted(farm_codes.items(), key=lambda kv: code_order(kv[1])):
        row = {"farm_code": code, "in_route_model": farm in loc_by.index, "group_code": "", "area_ha": "",
               "zone": "", "road_km_one_way": "", "travel_h_one_way": "", "flying_h": "",
               "lat_approx": "", "lon_approx": "", "vehicle_suitability": "unknown",
               "weather_code": weather_codes.get(farm_weather.get(farm, ""), "")}
        if farm in loc_by.index:
            r = loc_by.loc[farm]
            lat, lon = float(r["Latitude"]), float(r["Longitude"])
            km, hours = sh.road_leg(base_lat, base_lon, lat, lon, factor, speed)
            if abs(km - float(r["Road km one way"])) > 1e-6:
                raise SystemExit("recomputed road km differs from the workbook")
            exact[code] = (lat, lon)
            row.update({"group_code": r["Group"], "area_ha": float(r["Area (ha)"]), "zone": r["Zone"],
                        "road_km_one_way": sh.round_to(km, sh.ROAD_KM_STEP),
                        "travel_h_one_way": sh.round_to(hours, sh.TRAVEL_H_STEP),
                        "flying_h": round(float(r["Flying h (area ÷ rate + setup)"]), 2),
                        "lat_approx": sh.round_coord(lat), "lon_approx": sh.round_coord(lon)})
        farm_rows.append(row)
    farms = pd.DataFrame(farm_rows)

    travel = [{"from_code": "BASE", "to_code": c, "pair_type": "base_to_farm",
               "road_km": sh.round_to(sh.road_leg(base_lat, base_lon, *exact[c], factor, speed)[0], sh.ROAD_KM_STEP),
               "travel_h": sh.round_to(sh.road_leg(base_lat, base_lon, *exact[c], factor, speed)[1], sh.TRAVEL_H_STEP)}
              for c in farms.loc[farms["in_route_model"], "farm_code"]]
    groups = farms[farms["in_route_model"]].groupby("group_code")["farm_code"].apply(list).to_dict()
    for _, a, b in sh.same_group_pairs(groups):
        km, hours = sh.road_leg(*exact[a], *exact[b], factor, speed)
        travel.append({"from_code": a, "to_code": b, "pair_type": "same_group",
                       "road_km": sh.round_to(km, sh.ROAD_KM_STEP), "travel_h": sh.round_to(hours, sh.TRAVEL_H_STEP)})

    # --- flights, plan vs actual, weather ------------------------------------------------------
    flights = pd.DataFrame({
        "flight_date": flog["date"].dt.strftime("%Y-%m-%d"), "drone_code": flog["Drone"].map(drone_codes),
        "farm_code": flog["Farm"].map(farm_codes), "area_ha": flog["Area (ha) – processing file"],
        "pilot_code": flog["Pilot"].map(pilot_codes).fillna(""),
    }).sort_values(["flight_date", "drone_code", "farm_code"], key=lambda s: s.astype(str)).reset_index(drop=True)
    if flights[["drone_code", "farm_code"]].isna().any().any():
        raise SystemExit("a flight could not be coded")

    pva_rows = pd.concat([
        pd.DataFrame({"farm_code": svc["Farm"].map(farm_codes), "plan_source": "tracker",
                      "planned_date": svc["Tracker scheduled date"].map(iso),
                      "completed_date": svc["Completed date"].map(iso)}),
        pd.DataFrame({"farm_code": pva["Farm"].map(farm_codes), "plan_source": "plan",
                      "planned_date": pva["Planned date"].map(iso), "completed_date": pva["Completed date"].map(iso)}),
    ]).sort_values(["plan_source", "completed_date", "planned_date", "farm_code"]).reset_index(drop=True)

    wframes = []
    for stem, code in weather_codes.items():
        raw = pd.read_csv(stems[stem], dtype=str, keep_default_na=False, encoding="utf-8")
        w = raw.rename(columns={"datetime": "date"})[["date"] + WEATHER_COLUMNS]
        w.insert(0, "weather_code", code)
        wframes.append(w)
    weather = pd.concat(wframes, ignore_index=True)

    # --- groups and draft schedule --------------------------------------------------------------
    fg = sheet(wb, "Farm_Groups")
    fg = fg[fg["Group"].astype(str).str.match(GROUP_RE)]
    farm_groups = pd.DataFrame({
        "group_code": fg["Group"], "trip_type": fg["Trip type"],
        "farm_codes_route_order": [" > ".join(sh.map_route(r, farm_codes)) for r in fg["Farms in route order"]],
        "farms": fg["No. of farms"], "area_ha": fg["Area (ha)"],
        "road_km_round_trip": [sh.round_to(float(v), sh.ROAD_KM_STEP) for v in fg["Road km (round trip)"]],
        "travel_h": [sh.round_to(float(v), sh.TRAVEL_H_STEP) for v in fg["Travel h"]],
        "flying_setup_h": [round(float(v), 2) for v in fg["Flying + setup h"]],
        "total_h": [sh.round_to(float(v), sh.TRAVEL_H_STEP) for v in fg["Total h"]],
        "drone_days_needed": fg["Drone-days needed"], "check": fg["Check"],
        "trip_type_reason": [sh.redact(v, redact_terms) for v in fg["Why this trip type"].fillna("")],
        "plan_status": DRAFT,
    })
    schedule = schedule_rows(wb, redact_terms)

    outputs = {"farms.csv": farms, "travel_matrix.csv": pd.DataFrame(travel), "weather_daily.csv": weather,
               "flights.csv": flights, "plan_vs_actual.csv": pva_rows, "farm_groups.csv": farm_groups,
               "group_schedule_draft.csv": schedule}
    for name, frame in outputs.items():
        frame.to_csv(out / name, index=False, encoding="utf-8", lineterminator="\n")

    key = {"farm_key.csv": pd.DataFrame({"real_name": list(farm_codes), "code": list(farm_codes.values())}),
           "drone_key.csv": pd.DataFrame({"real_name": list(drone_codes), "code": list(drone_codes.values())}),
           "pilot_key.csv": pd.DataFrame({"real_name": list(pilot_codes), "code": list(pilot_codes.values())}),
           "weather_key.csv": pd.DataFrame({"real_name": list(weather_codes), "code": list(weather_codes.values())})}
    for name, frame in key.items():
        frame.to_csv(key_dir / name, index=False, encoding="utf-8")

    for name, frame in outputs.items():
        print(f"{name}: {len(frame)} rows")
    print(f"Key written outside the repository ({len(key)} files).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
