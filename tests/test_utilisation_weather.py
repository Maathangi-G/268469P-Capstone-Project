from __future__ import annotations

import pandas as pd
import pytest

from agriflight.utilisation.weather import (
    FlyabilityRule, WeatherFormatError, daily_fleet_flyability, flag_flyable, load_weather_dir,
    monthly_flyable_summary, read_weather_csv,
)
from utilisation_fixtures import write_weather

RULE = FlyabilityRule(max_rain_mm=10, max_wind_kmh=30, fleet_min_share=0.5)


def test_unit_id_kept_as_text_and_values_parsed(tmp_path):
    path = write_weather(tmp_path, "9.10.1", [("2030-03-04", "2.5", "12")])
    df = read_weather_csv(path)
    assert df.loc[0, "farm_division_id"] == "9.10.1"
    assert df.loc[0, "precip"] == 2.5 and df.loc[0, "date"] == pd.Timestamp("2030-03-04")


def test_missing_required_column_is_an_error(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("farm_division_id,datetime,precip\n9.1.1,2030-03-04,1\n", encoding="utf-8")
    with pytest.raises(WeatherFormatError, match="windspeed"):
        read_weather_csv(p)


def test_load_dir_reports_bad_dates_and_duplicates(tmp_path):
    write_weather(tmp_path, "9.1.1", [("2030-03-04", "1", "5"), ("not-a-date", "1", "5"),
                                      ("2030-03-04", "99", "5")])
    weather, issues = load_weather_dir(tmp_path)
    assert len(weather) == 1 and weather.loc[0, "precip"] == 1  # first duplicate kept
    assert set(issues["issue"]) == {"invalid date or blank unit id",
                                    "duplicate unit-date (later row dropped)"}


def test_empty_folder_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_weather_dir(tmp_path)


def test_flyable_thresholds_are_strict_and_missing_is_unknown(tmp_path):
    write_weather(tmp_path, "9.1.1", [("2030-03-04", "9.9", "29.9"),   # flyable
                                      ("2030-03-05", "10", "5"),       # rain at threshold -> no
                                      ("2030-03-06", "0", "30"),       # wind at threshold -> no
                                      ("2030-03-07", "", "5")])        # missing rain -> unknown
    weather, _ = load_weather_dir(tmp_path)
    fly = flag_flyable(weather, RULE)["flyable"].tolist()
    assert fly[:3] == [True, False, False] and pd.isna(fly[3])


def test_fleet_day_share_rule_and_no_data_days(tmp_path):
    write_weather(tmp_path, "9.1.1", [("2030-03-04", "0", "5"), ("2030-03-05", "20", "5")])
    write_weather(tmp_path, "9.2.1", [("2030-03-04", "20", "5"), ("2030-03-05", "20", "5")])
    weather, _ = load_weather_dir(tmp_path)
    daily = daily_fleet_flyability(flag_flyable(weather, RULE), RULE, "2030-03-04", "2030-03-06")
    d = daily.set_index("date")
    assert d.loc["2030-03-04", "share_farms_flyable"] == 0.5
    assert bool(d.loc["2030-03-04", "fleet_flyable"]) is True     # 0.5 >= 0.5
    assert bool(d.loc["2030-03-05", "fleet_flyable"]) is False
    assert pd.isna(d.loc["2030-03-06", "fleet_flyable"])           # no weather -> unknown
    assert d.loc["2030-03-06", "farms_with_weather"] == 0


def test_monthly_summary_separates_unknown_from_not_flyable(tmp_path):
    write_weather(tmp_path, "9.1.1", [("2030-03-04", "0", "5"), ("2030-03-05", "20", "5")])
    weather, _ = load_weather_dir(tmp_path)
    daily = daily_fleet_flyability(flag_flyable(weather, RULE), RULE, "2030-03-04", "2030-03-10")
    row = monthly_flyable_summary(daily).iloc[0]
    assert row["calendar_days"] == 7 and row["working_days"] == 5
    assert row["flyable_working_days"] == 1 and row["non_flyable_working_days"] == 1
    assert row["working_days_no_weather"] == 3
    assert row["share_working_days_flyable"] == 0.5


@pytest.mark.parametrize("kwargs", [dict(max_rain_mm=0, max_wind_kmh=30, fleet_min_share=0.5),
                                    dict(max_rain_mm=10, max_wind_kmh=30, fleet_min_share=0)])
def test_rule_validation(kwargs):
    with pytest.raises(ValueError):
        FlyabilityRule(**kwargs)
