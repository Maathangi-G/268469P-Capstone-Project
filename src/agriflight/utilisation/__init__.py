"""Drone utilisation, weather flyability and plan-vs-actual analysis.

Turns a flight log, a plan/schedule record and daily weather files into the
fleet-utilisation and schedule-slippage evidence used to answer: is the drone
fleet over-resourced, and how much does weather explain schedule changes?

All thresholds and capacities are explicit, required inputs (no hidden
defaults). Missing weather is unknown, never zero rain and never flyable.
"""

from agriflight.utilisation.fleet import (
    FleetAssumptions,
    daily_fleet,
    drone_day_log,
    monthly_utilisation,
    period_totals,
    prepare_flights,
)
from agriflight.utilisation.slippage import (
    SlipThresholds,
    likely_reason,
    plan_vs_actual,
    slip_status,
    status_summary,
)
from agriflight.utilisation.weather import (
    FlyabilityRule,
    combine_weather,
    daily_fleet_flyability,
    flag_flyable,
    load_weather_dir,
    monthly_flyable_summary,
    parse_weather,
    read_weather_csv,
)

__all__ = [
    "FleetAssumptions", "daily_fleet", "drone_day_log", "monthly_utilisation", "period_totals",
    "prepare_flights", "SlipThresholds", "likely_reason", "plan_vs_actual", "slip_status",
    "status_summary", "FlyabilityRule", "daily_fleet_flyability", "flag_flyable",
    "load_weather_dir", "monthly_flyable_summary", "read_weather_csv", "parse_weather",
    "combine_weather",
]
