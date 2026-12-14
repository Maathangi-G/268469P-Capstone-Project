"""Fictional fixtures for the utilisation package. No real farms, drones or weather."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

HEADER = ("farm_division_id,division,latitude,longitude,datetime,tempmax,tempmin,temp,humidity,"
          "precip,precipprob,windspeed,cloudcover,conditions")


def write_weather(folder: Path, unit: str, rows: list[tuple[str, str, str]]) -> Path:
    """rows = (date, precip, windspeed) as text; blanks allowed."""
    folder.mkdir(parents=True, exist_ok=True)
    lines = [HEADER] + [f"{unit},Demo_{unit},7.0,80.0,{d},30,24,27,80,{p},50,{w},50,Clear"
                        for d, p, w in rows]
    path = folder / f"{unit.replace('.', '_')}_demo_weather.csv"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def demo_flights() -> pd.DataFrame:
    # Week of Mon 2030-03-04 .. Sun 2030-03-10 (a fictional year).
    return pd.DataFrame([
        ("2030-03-04", "D1", "U-01", "300"),
        ("2030-03-04", "D1", "U-02", "250"),   # D1 = 550 ha -> above 500 capacity
        ("2030-03-04", "D2", "U-03", "100"),   # 100/500 = 0.2 -> light day
        ("2030-03-05", "D1", "U-04", "200"),
        ("2030-03-09", "D2", "U-05", "50"),    # Saturday flight
    ], columns=["flight_date", "drone_id", "unit_id", "area_ha"])
