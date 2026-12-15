"""Streamlit view: fleet utilisation, weather, plan-vs-actual and result tables from data/shareable.

Presentation only: the numbers come from ``agriflight.services.fleet_weather``.
"""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

from agriflight.services.fleet_weather import (NOVEMBER_FILE, PREDICTION_FILE, cp_sat_matches_baseline,
                                               fleet_weather, month_view, november_notes, november_view,
                                               prediction_view, read_result)

REPO = Path(__file__).resolve().parents[1]
ASSUMPTIONS = REPO / "examples" / "utilisation" / "assumptions_example.json"
# Optional overrides (used by the tests to point at fictional files).
SHAREABLE_ENV = "AGRIFLIGHT_SHAREABLE_DIR"
REPORTS_ENV = "AGRIFLIGHT_REPORTS_DIR"


def _shareable_dir() -> Path:
    return Path(os.environ.get(SHAREABLE_ENV) or REPO / "data" / "shareable")


def _reports_dir() -> Path:
    return Path(os.environ.get(REPORTS_ENV) or REPO / "reports")


@st.cache_data(show_spinner="Summarising the shareable dataset...")
def _summary(shareable: str, assumptions: str):
    return fleet_weather(Path(shareable), Path(assumptions))


def render() -> None:
    st.subheader("Fleet & weather")
    st.info("Anonymised company data from `data/shareable/` (codes only, coordinates rounded); not synthetic. "
            "Descriptive and draft results: not dispatch authorisation and no claim of savings.",
            title="Anonymised operational data", icon=":material/info:")
    shareable = _shareable_dir()
    if not (shareable / "flights.csv").exists():
        st.warning("The shareable dataset is not available in this copy of the repository.")
        return
    fw = _summary(str(shareable), str(ASSUMPTIONS))
    t = fw.totals

    with st.container(horizontal=True):
        st.metric("Fleet utilisation", f"{t['fleet_utilisation']:.1%}", border=True,
                  help="Hectares flown / (drones x 500 ha x working days); capacity is a company estimate.")
        st.metric("Drones needed per working day", f"{t['drones_needed_per_working_day']:.2f}", border=True)
        st.metric("On plan (plan source)", f"{fw.on_plan_rate['plan']:.1%}", border=True)
        st.metric("On plan (tracker source)", f"{fw.on_plan_rate['tracker']:.1%}", border=True)
    st.caption(f"Period {fw.period[0]} to {fw.period[1]}; {int(t['farm_flights'])} farm flights, "
               f"{t['ha_flown']:,.0f} ha. Assumptions: `examples/utilisation/assumptions_example.json`.")

    table = month_view(fw)
    with st.container(border=True):
        st.markdown("**Monthly utilisation and flyable working days**")
        chart = table[["Month", "Working days", "Flyable working days", "Days with a flight"]].melt(
            "Month", var_name="Measure", value_name="Days")
        st.bar_chart(chart, x="Month", y="Days", color="Measure", stack=False,
                     alt="Working days, flyable working days and days with a flight per month")
        st.dataframe(table, hide_index=True, alt="Monthly utilisation and flyable working days",
                     column_config={"Fleet utilisation": st.column_config.NumberColumn(format="percent"),
                                    "Hectares flown": st.column_config.NumberColumn(format="%.0f"),
                                    "Drones needed per working day": st.column_config.NumberColumn(format="%.2f")})
        st.caption("Flyable = rain and wind below the thresholds in the assumptions on at least half of the "
                   "weather locations (recorded daily weather, not a forecast).")

    with st.container(border=True):
        st.markdown("**Plan vs actual: status and likely reason**")
        source = st.segmented_control("Plan source", ["plan", "tracker"], default="plan", key="fw_plan_source")
        source = source or "plan"
        counts = fw.status[source].rename(columns={"status": "Status", "likely_reason": "Likely reason",
                                                   "records": "Records"})
        st.dataframe(counts, hide_index=True, alt=f"Plan-vs-actual status counts, {source} source")
        st.caption("Likely reasons are rule-based labels from the weather on the planned date; they are not "
                   "recorded causes. Tracker dates can be rewritten after a move, which hides delays.")

    reports = _reports_dir()
    with st.container(border=True):
        st.markdown("**Late-flight prediction results** (test set)")
        summary = read_result(reports, PREDICTION_FILE)
        if summary is None:
            st.info("No prediction results in this copy. Run `python scripts/run_prediction.py` to create "
                    "`reports/prediction/summary.csv`; see `docs/late_flight_prediction.md`.",
                    icon=":material/hourglass_empty:")
        else:
            st.dataframe(prediction_view(summary), hide_index=True, alt="Late-flight prediction metrics by model")
            st.caption("slip > 0 is the primary, pre-registered result; slip > 2 and slip > 5 are sensitivity "
                       "analyses. B2 is a post-hoc baseline, never used for model selection.")

    with st.container(border=True):
        st.markdown("**November 2026 scheduling comparison** (anonymised scenario, 92 farms)")
        comparison = read_result(reports, NOVEMBER_FILE)
        if comparison is None:
            st.info("No comparison results in this copy. Run `python scripts/build_november_scenario.py` and "
                    "`python scripts/evaluate_november.py` (about 30 minutes); see `docs/scheduling_real_month.md`.",
                    icon=":material/hourglass_empty:")
            return
        try:
            view = november_view(comparison)
        except ValueError as exc:
            st.warning(f"The comparison file is in an older layout; rerun `python scripts/evaluate_november.py`. "
                       f"({exc})")
            return
        st.dataframe(view, hide_index=True, alt="November 2026: recorded plan, rule baseline, CP-SAT month and "
                                                "CP-SAT weekly for three fleets",
                     column_config={"Breaches": st.column_config.TextColumn(width="large")})
        st.markdown("\n".join(f"- {n}" for n in november_notes(view, cp_sat_matches_baseline(reports))))
        st.caption("Window: planned date +/- 5 days; the start is hard (no flight before planned date - 5 days), "
                   "the end soft (late jobs are counted). All plans are scored by the same checker and metrics. "
                   "The recorded plan had information the models do not (weather, holidays, leave, overnight "
                   "trips). 3 crews x 3 drones is a sensitivity case, not an approved fleet.")
