"""Build the November 2026 scheduling scenario from data/shareable.

Usage (repository root, virtual environment active):

    python scripts/build_november_scenario.py

Reads flights.csv, farms.csv, travel_matrix.csv and plan_vs_actual.csv from
data/shareable/ and the assumptions in
examples/scheduling_real_month/nov2026_assumptions.json. Writes two scenarios in
the existing scheduling format (see examples/scheduling_demo):

* data/shareable/scenarios/nov2026/          - the assumed fleet (3 drones)
* data/shareable/scenarios/nov2026_2drones/  - the same jobs with one drone fewer

Both are derived from the anonymised shareable data only. No network access.
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

import pandas as pd

from agriflight.scheduling.contracts import load_scenario
from agriflight.scheduling.month_scenario import build_month_scenario, write_scenario

REPO = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Build the November 2026 scenario from data/shareable.")
    p.add_argument("--shareable-dir", type=Path, default=REPO / "data" / "shareable")
    p.add_argument("--assumptions", type=Path,
                   default=REPO / "examples" / "scheduling_real_month" / "nov2026_assumptions.json")
    p.add_argument("--output-dir", type=Path, default=REPO / "data" / "shareable" / "scenarios")
    args = p.parse_args(argv)

    def csv(name: str) -> pd.DataFrame:
        return pd.read_csv(args.shareable_dir / name, dtype=str, keep_default_na=False, encoding="utf-8")

    inputs = [csv(n) for n in ("flights.csv", "farms.csv", "travel_matrix.csv", "plan_vs_actual.csv")]
    base = json.loads(args.assumptions.read_text(encoding="utf-8"))
    fewer = copy.deepcopy(base)
    fewer["drones"] = base["drones"] - 1
    fewer["scenario_id"] = base["scenario_id"].replace(f"{base['drones']}DRONES", f"{fewer['drones']}DRONES")
    fewer["constraints_included"] = [c.replace(f"x {base['drones']} drones", f"x {fewer['drones']} drones")
                                     for c in base["constraints_included"]]
    fewer["notes"] = (f"Variant: the same jobs with {fewer['drones']} drones instead of {base['drones']}. "
                      + base.get("notes", ""))
    for folder, a in (("nov2026", base), (f"nov2026_{fewer['drones']}drones", fewer)):
        frames, meta, left_out = build_month_scenario(*inputs, a)
        out = args.output_dir / folder
        write_scenario(frames, meta, out)
        sc = load_scenario(out)                       # the written scenario must pass the contract
        print(f"{folder}: {len(sc.jobs)} jobs, {len(sc.bundles)} bundles, {len(sc.travel)} travel entries, "
              f"horizon {sc.horizon[0]} to {sc.horizon[-1]}; farms left out: {len(left_out)}; "
              f"input warnings: {sum(i['severity'] == 'warning' for i in sc.issues)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
