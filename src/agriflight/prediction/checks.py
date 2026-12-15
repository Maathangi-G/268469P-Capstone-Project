"""Post-hoc check for the late-flight target: the multi-day trip artefact.

A group that needs more than one drone-day (an overnight trip) cannot fly all of
its farms on one planned date. If every farm carries the trip's first date, some
farms are flown on the trip's later days and count as "late" by construction.
Definition used here: a late flight is "within the trip's own length" when the farm
is in a multi-day group and ``1 <= slip_days <= trip_days - 1`` (for a 2-day trip,
slip of exactly 1 day). This is an upper bound on the artefact: a real 1-day delay
on such a trip is counted too.
"""

from __future__ import annotations

import pandas as pd

from agriflight.prediction.features import TARGET


def trip_length_artefact(table: pd.DataFrame) -> pd.DataFrame:
    """Per multi-day group: late flights, those within the trip length, and their shares."""
    late = table[table[TARGET] == 1]
    total_late = len(late)
    multi = late[late["trip_days"] > 1]
    rows = []
    for code, g in multi.groupby("group_code", sort=True):
        within = int((g["slip_days"] <= g["trip_days"] - 1).sum())
        rows.append({"group_code": code, "trip_days": int(g["trip_days"].iloc[0]),
                     "late_flights": len(g), "late_within_trip_length": within,
                     "share_of_group_late": within / len(g),
                     "share_of_all_late": within / total_late if total_late else float("nan")})
    out = pd.DataFrame(rows, columns=["group_code", "trip_days", "late_flights", "late_within_trip_length",
                                      "share_of_group_late", "share_of_all_late"])
    within_all = int(out["late_within_trip_length"].sum()) if len(out) else 0
    total = {"group_code": "ALL late flights", "trip_days": pd.NA, "late_flights": total_late,
             "late_within_trip_length": within_all, "share_of_group_late": pd.NA,
             "share_of_all_late": within_all / total_late if total_late else float("nan")}
    return pd.concat([out, pd.DataFrame([total])], ignore_index=True)
