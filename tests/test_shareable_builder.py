"""Tests for the anonymised shareable-dataset builder. Fictional fixtures only."""

from __future__ import annotations

import importlib.util
import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from agriflight import shareable as sh

REPO = Path(__file__).resolve().parents[1]
BASE = (7.40, 80.40)
FACTOR, SPEED = 1.22, 53.0
# Fictional names; each must disappear from the published output.
FARMS = {  # name: (group, area, lat, lon, zone, weather stem)
    "Zephyr Grove Estate": ("G01", 20.0, 7.512345, 80.456789, "Near", "9_1_1_Zephyr_Grove"),
    "Amberfield Holdings": ("G01", 35.5, 7.534567, 80.478901, "Near", "9_2_1_Amberfield"),
    "Quillon Ridge Farm": ("G02", 12.25, 7.987654, 79.876543, "Far", "9_3_1_Quillon_Ridge"),
}
UNLOCATED = "Marrowby Smallholding"   # flown, but not in the route model and no weather file
PILOTS = ("Orlanthe", "Brisevar")


def _load(name: str):
    path = REPO / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --- pure rules ----------------------------------------------------------------------------------

@pytest.mark.parametrize("i,code", [(0, "A"), (25, "Z"), (26, "AA"), (27, "AB"), (51, "AZ"), (52, "BA"),
                                    (701, "ZZ"), (702, "AAA")])
def test_alpha_code(i, code):
    assert sh.alpha_code(i) == code


def test_codes_follow_first_date_not_alphabet():
    first = {"Aardvark": date(2030, 3, 5), "Zebra": date(2030, 3, 1), "Mango": date(2030, 3, 3)}
    codes = sh.assign_codes(first, "salt-1", sh.farm_code)
    assert codes == {"Zebra": "Farm A", "Mango": "Farm B", "Aardvark": "Farm C"}


def test_ties_broken_by_salt_not_by_name():
    names = [f"Name{i:02d}" for i in range(12)]
    first = {n: date(2030, 3, 1) for n in names}

    def order(salt):
        codes = sh.assign_codes(first, salt, sh.farm_code)
        return tuple(sorted(names, key=lambda n: (len(codes[n]), codes[n])))

    orders = {order(s) for s in ("a", "b", "c", "d")}
    assert len(orders) > 1                          # the salt, not the name, sets the tie order
    assert orders != {tuple(names)}                 # not simply alphabetical
    assert order("a") == order("a")                 # deterministic for a given salt
    with pytest.raises(ValueError):
        sh.assign_codes(first, "", sh.farm_code)


@pytest.mark.parametrize("value,step,expected", [(17.4, 5, 15.0), (17.5, 5, 20.0), (2.4, 5, 0.0),
                                                 (0.37, 0.25, 0.25), (0.375, 0.25, 0.5), (1.12, 0.25, 1.0)])
def test_round_to(value, step, expected):
    assert sh.round_to(value, step) == expected


def test_round_coord_and_decimals():
    assert sh.round_coord(7.625609) == 7.6 and sh.round_coord(80.349) == 80.3
    assert sh.decimals_of("7.6") == 1 and sh.decimals_of("80") == 0 and sh.decimals_of("7.625") == 3


def test_haversine_and_road_leg():
    assert sh.haversine_km(7.0, 80.0, 7.0, 80.0) == 0
    assert sh.haversine_km(0, 0, 1, 0) == pytest.approx(111.195, abs=0.01)
    km, h = sh.road_leg(0, 0, 1, 0, 1.22, 53)
    assert km == pytest.approx(111.195 * 1.22, abs=0.02) and h == pytest.approx(km / 53)


def test_map_route_rejects_unknown_names():
    codes = {"Alpha": "Farm A", "Beta": "Farm B"}
    assert sh.map_route("Alpha  →  Beta", codes) == ["Farm A", "Farm B"]
    with pytest.raises(KeyError) as err:
        sh.map_route("Alpha → Gamma", codes)
    assert "Gamma" not in str(err.value)          # the error never echoes a real name


def test_redact_free_text():
    assert sh.redact("Trips from Fictionaltown and FICTIONALTOWN", ["Fictionaltown"]) == "Trips from BASE and BASE"
    assert sh.redact("nothing to hide", []) == "nothing to hide"


def test_full_travel_rows_and_hours_from_rounded_km():
    exact = {"Farm B": (7.0, 80.1), "Farm A": (7.0, 80.0), "Farm C": (7.5, 80.0)}
    groups = {"Farm A": "G01", "Farm B": "G01", "Farm C": "G02"}
    rows = sh.full_travel_rows((7.0, 79.9), exact, groups, 1.22, 53.0)
    assert [(r["from_code"], r["to_code"], r["pair_type"]) for r in rows] == [
        ("BASE", "Farm A", "base_to_farm"), ("BASE", "Farm B", "base_to_farm"), ("BASE", "Farm C", "base_to_farm"),
        ("Farm A", "Farm B", "same_group"), ("Farm A", "Farm C", "farm_to_farm"), ("Farm B", "Farm C", "farm_to_farm")]
    for r in rows:
        assert r["road_km"] % sh.ROAD_KM_STEP == 0 and r["travel_h"] == round(r["road_km"] / 53.0, 3)
    assert rows[3]["road_km"] == 15.0                       # 11.04 km x 1.22 = 13.5 -> 15
    assert sh.hours_from_km(0.0, 53) == 0 and sh.hours_from_km(53.0, 53) == 1.0
    with pytest.raises(ValueError):
        sh.hours_from_km(10, 0)


def test_same_group_pairs_only_within_groups():
    pairs = sh.same_group_pairs({"G01": ["Farm B", "Farm A", "Farm C"], "G02": ["Farm D"]})
    assert pairs == [("G01", "Farm A", "Farm B"), ("G01", "Farm A", "Farm C"), ("G01", "Farm B", "Farm C")]


def test_key_location_must_be_outside_repository(tmp_path):
    with pytest.raises(ValueError):
        sh.check_key_location(REPO / "data" / "key", REPO)
    assert sh.check_key_location(tmp_path / "key", REPO) == (tmp_path / "key").resolve()


# --- end-to-end with a fictional workbook --------------------------------------------------------

def _title_rows(ws, n=3):
    for i in range(n):
        ws.append([f"Fictional title row {i + 1}"] if i == 0 else [])


def _workbook(path: Path) -> None:
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    ws = wb.create_sheet("Assumptions")
    _title_rows(ws)
    ws.append(["Input", "Value", "Unit", "Source / note"])
    for label, value in [("Base latitude (Fictionaltown)", BASE[0]), ("Base longitude (Fictionaltown)", BASE[1]),
                         ("Road distance factor", FACTOR), ("Average road speed", SPEED)]:
        ws.append([label, value, "", ""])

    ws = wb.create_sheet("Farm_Locations")
    _title_rows(ws)
    ws.append(["Farm", "Group", "Area (ha)", "Latitude", "Longitude", "Coordinate source",
               "Straight-line km from base", "Road km one way", "Travel h one way",
               "Flying h (area ÷ rate + setup)", "Zone", "Weather location"])
    for name, (g, area, lat, lon, zone, stem) in FARMS.items():
        km, h = sh.road_leg(*BASE, lat, lon, FACTOR, SPEED)
        ws.append([name, g, area, lat, lon, "fixture", km / FACTOR, km, h, area / 70 + 0.25, zone, stem])

    ws = wb.create_sheet("Flight_Log")
    _title_rows(ws)
    ws.append(["Completed date", "Month", "Farm", "Area (ha) – processing file", "Drone", "Pilot", "Height",
               "Tracker scheduled date", "Weather location", "Source", "Tracker size (ha)"])
    flights = [(date(2030, 3, 4), "Amberfield Holdings", "UNIT-7", PILOTS[0]),
               (date(2030, 3, 4), "Zephyr Grove Estate", "UNIT-7", PILOTS[0]),
               (date(2030, 3, 5), "Quillon Ridge Farm", "UNIT-9", PILOTS[1]),
               (date(2030, 3, 6), UNLOCATED, "Not recorded", None),
               (date(2030, 4, 3), "Zephyr Grove Estate", "UNIT-9", PILOTS[1])]
    areas = {n: v[1] for n, v in FARMS.items()} | {UNLOCATED: 4.5}
    for d, farm, drone, pilot in flights:
        ws.append([d, d.replace(day=1), farm, areas[farm], drone, pilot, None, d, None, "fixture", areas[farm]])

    ws = wb.create_sheet("Sched_vs_Complete")
    _title_rows(ws)
    ws.append(["Farm", "Area (ha)", "Month", "Tracker scheduled date", "Completed date", "Drone used", "Pilot",
               "Slip (days)", "Status", "Weather location"])
    ws.append(["Zephyr Grove Estate", 20.0, None, date(2030, 3, 4), date(2030, 3, 4), "", "", 0, "", "9_1_1_Zephyr_Grove"])
    ws.append([UNLOCATED, 4.5, None, None, date(2030, 3, 6), "", "", None, "", None])

    ws = wb.create_sheet("Plan_vs_Actual")
    _title_rows(ws)
    ws.append(["Farm", "Area (ha)", "Planned date", "Planned team", "Planned drone", "Tracker scheduled date",
               "Completed date", "Drone used", "Pilot", "Slip (days)", "Status", "Weather location"])
    ws.append(["Quillon Ridge Farm", 12.25, date(2030, 3, 4), "", "", None, date(2030, 3, 5), "", "", 1, "",
               "9_3_1_Quillon_Ridge"])

    ws = wb.create_sheet("Farm_Groups")
    _title_rows(ws)
    ws.append(["Group", "Trip type", "Farms in route order", "No. of farms", "Area (ha)", "Route straight-line km",
               "Road km (round trip)", "Travel h", "Flying + setup h", "Total h", "Drone-days needed",
               "Ha per drone-day", "Check", "Why this trip type"])
    ws.append(["G01", "Day trip", "Zephyr Grove Estate  →  Amberfield Holdings", 2, 55.5, 30.1, 36.7, 0.69, 1.3,
               1.99, 1, 55.5, "OK", None])
    ws.append(["G02", "Day trip – long drive", "Quillon Ridge Farm", 1, 12.25, 90.0, 109.8, 2.07, 0.43, 2.5, 1,
               12.25, "OK", "Day trips from Fictionaltown would need 2 drone-days"])

    ws = wb.create_sheet("Group_Schedule")
    _title_rows(ws)
    ws.append(["A. November replay – fictional"])
    ws.append(["Group", "Trip type", "Drone-days", "Area (ha)", "Cadence due date", "Window start", "Window end",
               "Scheduled start", "Scheduled end", "Days vs due", "Within window?", "Days passed over and why"])
    ws.append(["G01", "Day trip", 1, 56, date(2030, 3, 4), date(2030, 2, 27), date(2030, 3, 9),
               date(2030, 3, 5), date(2030, 3, 5), 1.0, "Yes", None])
    ws.append(["G02", "Day trip – long drive", 1, 12, date(2030, 3, 6), date(2030, 3, 1), date(2030, 3, 11),
               None, None, None, "Not placed this month", "07 Mar rain/wind at 1 farm(s) near FICTIONALTOWN"])
    ws.append(["Finished by", date(2030, 3, 5)])
    wb.save(path)


def _weather(folder: Path) -> None:
    folder.mkdir()
    header = ("farm_division_id,division,latitude,longitude,datetime,tempmax,tempmin,temp,humidity,precip,"
              "precipprob,windspeed,cloudcover,conditions")
    for name, (_, _, lat, lon, _, stem) in FARMS.items():
        rows = [f"{stem[:5].replace('_', '.')},{name},{lat},{lon},2030-03-0{d},30,24,27,80,{d},50,10,50,Clear"
                for d in range(1, 8)]
        (folder / f"{stem}_weather_2030.csv").write_text("\n".join([header] + rows) + "\n", encoding="utf-8")
    (folder / "9_9_9_Unflown_Prospect_weather_2030.csv").write_text(header + "\n", encoding="utf-8")


@pytest.fixture()
def built(tmp_path):
    wb, wdir, out, key = tmp_path / "wb.xlsx", tmp_path / "weather", tmp_path / "out", tmp_path / "key"
    _workbook(wb)
    _weather(wdir)
    code = _load("build_shareable_dataset").main(["--workbook", str(wb), "--weather-dir", str(wdir),
                                                  "--output-dir", str(out), "--key-dir", str(key)])
    assert code == 0
    return out, key


def test_build_outputs_codes_only_and_key_stays_separate(built):
    out, key = built
    published = "\n".join(p.read_text(encoding="utf-8") for p in sorted(out.glob("*")))
    secrets_ = list(FARMS) + [UNLOCATED, *PILOTS, "UNIT-7", "UNIT-9", "Fictionaltown", "Unflown"]
    secrets_ += [v[5] for v in FARMS.values()] + ["Zephyr", "Amberfield", "Quillon", "Marrowby", "Orlanthe"]
    assert [s for s in secrets_ if s.lower() in published.lower()] == []
    assert not list(out.glob("*key*")) and not list(out.glob("*salt*"))
    farm_key = pd.read_csv(key / "farm_key.csv")
    assert set(farm_key["real_name"]) == set(FARMS) | {UNLOCATED}
    assert (key / "tie_break_salt.txt").exists()


def test_build_codes_rounding_and_travel(built):
    out, key = built
    farms = pd.read_csv(out / "farms.csv", dtype=str, keep_default_na=False)
    assert list(farms["farm_code"]) == ["Farm A", "Farm B", "Farm C", "Farm D"]
    codes = dict(pd.read_csv(key / "farm_key.csv").values)
    assert codes["Quillon Ridge Farm"] == "Farm C" and codes[UNLOCATED] == "Farm D"   # by first flight
    assert {codes["Amberfield Holdings"], codes["Zephyr Grove Estate"]} == {"Farm A", "Farm B"}
    located = farms[farms["in_route_model"] == "True"]
    assert all(sh.decimals_of(v) <= 1 for v in pd.concat([located["lat_approx"], located["lon_approx"]]))
    assert farms.loc[farms["farm_code"] == "Farm D", ["lat_approx", "group_code", "weather_code"]].iloc[0].tolist() \
        == ["", "", ""]
    travel = pd.read_csv(out / "travel_matrix.csv")
    # full matrix (student decision 15 Dec 2026): 3 located farms -> 3 base legs + 3 farm pairs
    assert travel["pair_type"].value_counts().to_dict() == {"base_to_farm": 3, "farm_to_farm": 2, "same_group": 1}
    assert "Farm D" not in set(travel["from_code"]) | set(travel["to_code"])   # unlocated farm has no legs
    assert (travel["road_km"] % sh.ROAD_KM_STEP == 0).all()
    assert (travel["travel_h"] - (travel["road_km"] / SPEED).round(3)).abs().max() < 1e-9   # hours from rounded km
    assert len(pd.read_csv(out / "weather_daily.csv")["weather_code"].unique()) == 3   # unused file excluded
    flights = pd.read_csv(out / "flights.csv", dtype=str, keep_default_na=False)
    assert set(flights["drone_code"]) == {"D1", "D2", sh.NOT_RECORDED}
    assert set(flights["pilot_code"]) == {"P1", "P2", ""}
    sched = pd.read_csv(out / "group_schedule_draft.csv", dtype=str, keep_default_na=False)
    assert (sched["plan_status"] == "draft_not_dispatch_authorisation").all() and len(sched) == 2
    assert sched.loc[1, "placement"] == "Not placed this month" and sched.loc[0, "days_vs_due"] == "1"
    assert sched.loc[1, "scheduled_start"] == "" and sched.loc[1, "within_window"] == ""
    assert sched.loc[1, "days_passed_over_and_why"].endswith("near BASE")
    groups = pd.read_csv(out / "farm_groups.csv")
    assert groups.loc[0, "farm_codes_route_order"].count("Farm ") == 2
    assert groups.loc[1, "trip_type_reason"] == "Day trips from BASE would need 2 drone-days"


def test_build_refuses_key_inside_repository(tmp_path):
    code = _load("build_shareable_dataset").main(["--workbook", str(tmp_path / "x.xlsx"),
                                                  "--weather-dir", str(tmp_path), "--output-dir",
                                                  str(tmp_path / "out"), "--key-dir", str(REPO / "data" / "k")])
    assert code == 2 and not (REPO / "data" / "k").exists()


def test_build_is_deterministic(built, tmp_path):
    out, key = built
    first = {p.name: p.read_bytes() for p in out.glob("*.csv")}
    wb, wdir = tmp_path / "wb.xlsx", tmp_path / "weather"
    assert _load("build_shareable_dataset").main(["--workbook", str(wb), "--weather-dir", str(wdir),
                                                  "--output-dir", str(out), "--key-dir", str(key)]) == 0
    assert first == {p.name: p.read_bytes() for p in out.glob("*.csv")}


def test_utilisation_runs_from_shareable_folder(built, tmp_path):
    out, _ = built
    res = tmp_path / "res"
    cfg = json.loads((REPO / "examples" / "utilisation" / "assumptions_example.json").read_text(encoding="utf-8"))
    cfg["period"] = {"start": "2030-03-01", "end": "2030-04-30"}
    cfg_path = tmp_path / "assumptions.json"
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
    code = _load("run_utilisation").main([
        "--shareable-dir", str(out), "--plan-source", "plan", "--output-dir", str(res),
        "--assumptions", str(cfg_path)])
    assert code == 0
    pva = pd.read_csv(res / "plan_vs_actual_plan.csv")
    assert pva.loc[0, "status"] == "Done later" and pva.loc[0, "rain_planned_mm"] == 4
    monthly = pd.read_csv(res / "monthly_utilisation.csv")
    assert monthly["farm_flights"].sum() == 5


def test_run_utilisation_rejects_mixed_inputs(tmp_path):
    mod = _load("run_utilisation")
    cfg = str(REPO / "examples" / "utilisation" / "assumptions_example.json")
    with pytest.raises(SystemExit):
        mod.main(["--shareable-dir", str(tmp_path), "--workbook", "x.xlsx", "--assumptions", cfg])
    with pytest.raises(SystemExit):
        mod.main(["--assumptions", cfg])
