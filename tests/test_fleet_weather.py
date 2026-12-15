"""Fleet & weather service and dashboard tab. Fictional fixtures only (no shareable or private rows)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from agriflight.services.fleet_weather import (NOVEMBER_DIR, NOVEMBER_FILE, PREDICTION_FILE,
                                               cp_sat_matches_baseline, fleet_weather, month_view, november_notes,
                                               november_view, prediction_view, read_result)

ASSUMPTIONS = {"period": {"start": "2030-03-01", "end": "2030-04-30"},
               "fleet": {"drones": 2, "capacity_ha_per_drone_day": 100, "light_day_share": 0.25},
               "flyability": {"max_rain_mm": 10, "max_wind_kmh": 30, "fleet_min_share": 0.5},
               "slippage": {"heavy_rain_mm": 10, "light_rain_mm": 2, "high_wind_kmh": 30}}


def write_fictional_shareable(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([("2030-03-04", "D1", "Farm A", "50", "P1"), ("2030-03-04", "D2", "Farm B", "30", "P2"),
                  ("2030-04-08", "D1", "Farm A", "50", "P1")],
                 columns=["flight_date", "drone_code", "farm_code", "area_ha", "pilot_code"]
                 ).to_csv(folder / "flights.csv", index=False)
    days = pd.date_range("2030-03-01", "2030-04-30")
    rows = [(code, d.strftime("%Y-%m-%d"), "12" if d.day == 5 else "0", "", "10", "", "", "", "", "", "")
            for code in ("W001", "W002") for d in days]
    pd.DataFrame(rows, columns=["weather_code", "date", "precip", "precipprob", "windspeed", "temp", "tempmax",
                                "tempmin", "humidity", "cloudcover", "conditions"]
                 ).to_csv(folder / "weather_daily.csv", index=False)
    pd.DataFrame({"farm_code": ["Farm A", "Farm B"], "weather_code": ["W001", "W002"]}
                 ).to_csv(folder / "farms.csv", index=False)
    pd.DataFrame([("Farm A", "plan", "2030-03-04", "2030-03-04"), ("Farm B", "plan", "2030-03-03", "2030-03-04"),
                  ("Farm A", "tracker", "2030-04-05", "2030-04-08")],
                 columns=["farm_code", "plan_source", "planned_date", "completed_date"]
                 ).to_csv(folder / "plan_vs_actual.csv", index=False)
    (folder / "assumptions.json").write_text(json.dumps(ASSUMPTIONS), encoding="utf-8")
    return folder


def write_fictional_comparison(reports: Path, cp_sat_moves_a_job: bool = False) -> None:
    """A made-up stage-8a comparison.csv (metrics as rows) and three itineraries; numbers are fictional."""
    folder = reports / NOVEMBER_DIR
    folder.mkdir(parents=True, exist_ok=True)
    metrics = ["method / status", "jobs scheduled", "jobs inside their window", "jobs before window start (hard)",
               "jobs after window end (soft, late)", "lateness days (sum)", "days outside window (sum)",
               "drone-days used", "travel legs (missing from matrix)", "road km", "travel hours",
               "estimated cost (LKR)", "checker: checks failed", "constraint breaches listed"]
    cols = {
        "MANUAL [nov2026]": ["recorded flights, reconstructed stop order", "3 of 3", "2 of 3", 0, 1, 4, 4, 3,
                             "6 (0)", "120", "2.40", "unknown", "x", "exceeds_working_day 2, resource_shared 1"],
        "Rule baseline [nov2026]": ["deterministic rule baseline", "3 of 3", "3 of 3", 0, 0, 0, 0, 2, "5 (0)", "130",
                                    "2.60", "unknown", "none", "none"],
        "CP-SAT month [nov2026]": ["CP-SAT feasible_optimality_not_established, warm start (...)", "3 of 3", "3 of 3",
                                   0, 0, 0, 0, 2, "5 (0)", "130", "2.60", "unknown", "none", "none"],
        "CP-SAT weekly [nov2026_3teams]": ["CP-SAT no_solution_within_limits: Stage 1 status UNKNOWN", *[""] * 13],
    }
    pd.DataFrame(cols, index=pd.Index(metrics, name="metric")).to_csv(reports / NOVEMBER_FILE)
    rows = [("2030-03-04", "TEAM1_D1", 0, "BASE"), ("2030-03-04", "TEAM1_D1", 1, "Farm A"),
            ("2030-03-04", "TEAM1_D1", 2, "Farm B"), ("2030-03-05", "TEAM2_D2", 1, "Farm C")]
    base = pd.DataFrame(rows, columns=["day", "bundle_id", "seq", "location_id"])
    base.to_csv(folder / "nov2026_rule_baseline_itinerary.csv", index=False)
    other = base.copy()
    if cp_sat_moves_a_job:
        other.loc[3, "day"] = "2030-03-06"
    other.to_csv(folder / "nov2026_cp_sat_month_itinerary.csv", index=False)


def test_november_view_and_notes(tmp_path):
    write_fictional_comparison(tmp_path)
    view = november_view(read_result(tmp_path, NOVEMBER_FILE))
    assert list(view["Plan"]) == ["Recorded plan", "Rule baseline", "CP-SAT month", "CP-SAT weekly"]
    assert list(view["Fleet"])[-1] == "3 crews x 3 drones (sensitivity)"
    manual = view.iloc[0]
    assert (manual["Jobs before window start"], manual["Jobs in window"], manual["Late jobs"],
            manual["Lateness days"], manual["Drone-days"], manual["Road km"], manual["Travel h"]) == \
        ("0", "2 of 3", "1", "4", "3", "120", "2.40")
    assert manual["Breaches"] == "2 routes over the 10 h day; 1 crew or drone used twice"
    weekly = view.iloc[3]
    assert weekly["Status"] == "no schedule within the limits" and weekly["Jobs scheduled"] == ""
    matches = cp_sat_matches_baseline(tmp_path)
    assert matches.to_dict("records") == [{"Fleet": "2 crews x 3 drones", "Plan": "CP-SAT month", "Jobs": 3,
                                           "Same as baseline": True}]
    notes = november_notes(view, matches)
    assert notes[0].startswith("CP-SAT returned the rule baseline's plan in 1 of the 1 cases")
    assert any("CP-SAT weekly, 3 crews x 3 drones (sensitivity): no schedule" in n for n in notes)
    assert any("not like-for-like" in n and "2 routes over the 10 h working day" in n for n in notes)
    assert any("No optimisation advantage" in n for n in notes)


def test_november_notes_do_not_assume_a_match(tmp_path):
    write_fictional_comparison(tmp_path, cp_sat_moves_a_job=True)
    view = november_view(read_result(tmp_path, NOVEMBER_FILE))
    matches = cp_sat_matches_baseline(tmp_path)
    assert not matches["Same as baseline"].any()
    assert november_notes(view, matches)[0] == "No CP-SAT plan equals the rule baseline's plan."
    empty = cp_sat_matches_baseline(tmp_path / "elsewhere")
    assert november_notes(view, empty)[0].startswith("CP-SAT itineraries are not available")


def test_old_comparison_layout_is_refused(tmp_path):
    old = pd.DataFrame({"metric": ["jobs scheduled"], "MANUAL (recorded)": ["3 of 3"], "Rule baseline": ["3 of 3"]})
    with pytest.raises(ValueError, match="expected layout"):
        november_view(old)


def test_fleet_weather_summary(tmp_path):
    folder = write_fictional_shareable(tmp_path / "shareable")
    fw = fleet_weather(folder, folder / "assumptions.json")
    assert list(fw.monthly["month"]) == ["2030-03", "2030-04"]
    march = fw.monthly.iloc[0]
    assert march["farm_flights"] == 2 and march["ha_flown"] == 80 and march["max_drones_same_day"] == 2
    weekdays = len(pd.bdate_range("2030-03-01", "2030-03-31"))      # Mon-Fri; 5 March 2030 is a Tuesday
    assert march["working_days"] == weekdays
    assert march["flyable_working_days"] == weekdays - 1             # 12 mm on 5 March at both locations
    assert fw.totals["farm_flights"] == 3
    assert fw.on_plan_rate["plan"] == pytest.approx(0.5) and fw.on_plan_rate["tracker"] == 0.0
    view = month_view(fw)
    assert "Flyable working days" in view.columns and len(view) == 2


def test_result_files_are_read_or_reported_missing(tmp_path):
    assert read_result(tmp_path, PREDICTION_FILE) is None and read_result(tmp_path, NOVEMBER_FILE) is None
    (tmp_path / "prediction").mkdir()
    pd.DataFrame([{"plan_source": "plan", "late_definition": "slip > 0", "analysis": "primary (pre-registered)",
                   "model": "M1_logistic", "pr_auc": 0.61234, "roc_auc": 0.7, "f1_late": 0.5, "recall_late": 0.5,
                   "precision_late": 0.5, "pr_auc_ci_low_by_date": 0.4, "pr_auc_ci_high_by_date": 0.8}]
                 ).to_csv(tmp_path / PREDICTION_FILE, index=False)
    view = prediction_view(read_result(tmp_path, PREDICTION_FILE))
    assert view.loc[0, "PR-AUC"] == 0.612 and view.loc[0, "PR-AUC 95% CI by date"] == "0.400-0.800"


# --- dashboard tab (headless) ---------------------------------------------------------------------

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = Path(__file__).resolve().parents[1] / "app" / "app.py"


def _text(at: AppTest) -> str:
    return "\n".join(str(e.value) for kind in ("markdown", "info", "warning", "caption", "subheader")
                     for e in getattr(at, kind))


def test_tab_shows_fictional_data_and_missing_results(tmp_path, monkeypatch):
    folder = write_fictional_shareable(tmp_path / "shareable")
    monkeypatch.setenv("AGRIFLIGHT_SHAREABLE_DIR", str(folder))
    monkeypatch.setenv("AGRIFLIGHT_REPORTS_DIR", str(tmp_path / "no_reports"))
    monkeypatch.delenv("AGRIFLIGHT_DATA_DIR", raising=False)
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not at.exception
    assert "Fleet & weather" in [t.label for t in at.tabs]
    labels = [m.label for m in at.metric]
    assert {"Fleet utilisation", "Drones needed per working day", "On plan (plan source)"} <= set(labels)
    text = _text(at)
    assert "Anonymised company data" in text
    assert "No prediction results in this copy" in text and "No comparison results in this copy" in text
    at.segmented_control(key="fw_plan_source").set_value("tracker").run()
    assert not at.exception


def test_tab_shows_result_tables_when_present(tmp_path, monkeypatch):
    folder = write_fictional_shareable(tmp_path / "shareable")
    reports = tmp_path / "reports"
    (reports / "prediction").mkdir(parents=True)
    (reports / "scheduling_nov2026").mkdir()
    pd.DataFrame([{"plan_source": "plan", "late_definition": "slip > 0", "analysis": "primary (pre-registered)",
                   "model": "B0_majority", "pr_auc": 0.3, "roc_auc": 0.5, "f1_late": 0, "recall_late": 0,
                   "precision_late": 0, "pr_auc_ci_low_by_date": 0.1, "pr_auc_ci_high_by_date": 0.5}]
                 ).to_csv(reports / PREDICTION_FILE, index=False)
    write_fictional_comparison(reports)
    monkeypatch.setenv("AGRIFLIGHT_SHAREABLE_DIR", str(folder))
    monkeypatch.setenv("AGRIFLIGHT_REPORTS_DIR", str(reports))
    monkeypatch.delenv("AGRIFLIGHT_DATA_DIR", raising=False)
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not at.exception
    frames = [d.value for d in at.dataframe]
    assert any("PR-AUC 95% CI by date" in f.columns for f in frames)
    nov = next(f for f in frames if "Jobs before window start" in f.columns)
    assert {"Jobs in window", "Late jobs", "Lateness days", "Drone-days", "Road km", "Travel h",
            "Breaches"} <= set(nov.columns)
    assert list(nov["Plan"]) == ["Recorded plan", "Rule baseline", "CP-SAT month", "CP-SAT weekly"]
    text = _text(at)
    assert "No prediction results in this copy" not in text
    assert "CP-SAT returned the rule baseline's plan in 1 of the 1 cases" in text
    assert "not like-for-like" in text and "start is hard" in text


def test_tab_warns_about_an_old_comparison_file(tmp_path, monkeypatch):
    folder = write_fictional_shareable(tmp_path / "shareable")
    reports = tmp_path / "reports"
    (reports / "scheduling_nov2026").mkdir(parents=True)
    pd.DataFrame({"metric": ["jobs scheduled"], "MANUAL (recorded)": ["3 of 3"]}).to_csv(reports / NOVEMBER_FILE,
                                                                                       index=False)
    monkeypatch.setenv("AGRIFLIGHT_SHAREABLE_DIR", str(folder))
    monkeypatch.setenv("AGRIFLIGHT_REPORTS_DIR", str(reports))
    monkeypatch.delenv("AGRIFLIGHT_DATA_DIR", raising=False)
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not at.exception
    assert "older layout" in _text(at)
