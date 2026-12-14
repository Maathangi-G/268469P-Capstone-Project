from __future__ import annotations

import pandas as pd
import pytest

from agriflight.utilisation import slippage as s
from agriflight.utilisation.weather import load_weather_dir
from utilisation_fixtures import write_weather

T = s.SlipThresholds(heavy_rain_mm=10, light_rain_mm=2, high_wind_kmh=30)


@pytest.mark.parametrize("planned,completed,expected", [
    (None, "2030-03-04", s.NOT_IN_PLAN), ("2030-03-04", None, s.NOT_COMPLETED),
    ("2030-03-04", "2030-03-04", s.ON_PLAN), ("2030-03-05", "2030-03-04", s.DONE_EARLIER),
    ("2030-03-04", "2030-03-06", s.DONE_LATER)])
def test_slip_status(planned, completed, expected):
    assert s.slip_status(pd.to_datetime(planned), pd.to_datetime(completed)) == expected


@pytest.mark.parametrize("status,rain,wind,expected", [
    (s.DONE_LATER, 12, 5, s.R_HEAVY), (s.DONE_LATER, 0, 35, s.R_HEAVY),
    (s.DONE_LATER, 3, 5, s.R_POSSIBLE), (s.DONE_LATER, 1, 5, s.R_NOT_WEATHER),
    (s.DONE_LATER, None, 5, s.R_NO_WEATHER),        # missing rain is never 0 mm
    (s.DONE_LATER, None, 40, s.R_HEAVY),            # known high wind still explains it
    (s.DONE_EARLIER, 15, 5, s.R_EARLY_RAIN), (s.DONE_EARLIER, 1, 5, s.R_EARLY_OPS),
    (s.DONE_EARLIER, None, None, s.R_NO_WEATHER),
    (s.NOT_IN_PLAN, None, None, s.R_ADDED), (s.ON_PLAN, 50, 50, s.R_NONE)])
def test_likely_reason(status, rain, wind, expected):
    assert s.likely_reason(status, rain, wind, T) == expected


def test_plan_vs_actual_joins_weather_and_summarises(tmp_path):
    write_weather(tmp_path, "9.1.1", [("2030-03-04", "15", "5"), ("2030-03-06", "0", "5")])
    weather, _ = load_weather_dir(tmp_path)
    records = pd.DataFrame([
        ("U-01", "9.1.1", "2030-03-04", "2030-03-06"),   # late, heavy rain on planned day
        ("U-02", "", "2030-03-04", "2030-03-05"),        # late, no weather location
        ("U-03", "9.1.1", "2030-03-06", "2030-03-06"),   # on plan
        ("U-04", "9.1.1", None, "2030-03-06"),           # added after plan
    ], columns=["unit_id", "weather_location", "planned_date", "completed_date"])
    pva = s.plan_vs_actual(records, weather, T).set_index("unit_id")
    assert pva.loc["U-01", "likely_reason"] == s.R_HEAVY
    assert pva.loc["U-01", "slip_days"] == 2 and pva.loc["U-01", "rain_completed_mm"] == 0
    assert pva.loc["U-02", "likely_reason"] == s.R_NO_WEATHER
    assert pva.loc["U-03", "status"] == s.ON_PLAN
    assert pva.loc["U-04", "likely_reason"] == s.R_ADDED
    counts, rate = s.status_summary(pva.reset_index())
    assert rate == pytest.approx(1 / 4) and counts["records"].sum() == 4


def test_threshold_validation():
    with pytest.raises(ValueError):
        s.SlipThresholds(heavy_rain_mm=2, light_rain_mm=10, high_wind_kmh=30)


def test_script_refuses_output_inside_repository(tmp_path):
    import importlib.util
    from pathlib import Path
    script = Path(__file__).resolve().parents[1] / "scripts" / "run_utilisation.py"
    spec = importlib.util.spec_from_file_location("run_utilisation", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cfg = Path(__file__).resolve().parents[1] / "examples" / "utilisation" / "assumptions_example.json"
    code = mod.main(["--workbook", str(tmp_path / "x.xlsx"), "--weather-dir", str(tmp_path),
                     "--assumptions", str(cfg), "--output-dir", str(script.parent / "out")])
    assert code == 2


def test_plan_vs_actual_custom_weather_key(tmp_path):
    write_weather(tmp_path, "9.1.1", [("2030-03-04", "15", "5")])
    weather, _ = load_weather_dir(tmp_path)
    weather["file_location"] = "loc-A"
    records = pd.DataFrame([("U-01", "loc-A", "2030-03-04", "2030-03-05")],
                           columns=["unit_id", "weather_location", "planned_date", "completed_date"])
    pva = s.plan_vs_actual(records, weather, T, weather_key="file_location")
    assert pva.loc[0, "likely_reason"] == s.R_HEAVY
