"""Compare MANUAL (recorded), rule-baseline and CP-SAT plans on the November 2026 scenarios.

Usage (repository root, virtual environment active, ortools installed):

    python scripts/build_november_scenario.py      # once, to (re)build the scenarios
    python scripts/evaluate_november.py --time-limit 300 --week-limit 60 --seed 42 --workers 1

Fleets (each a scenario folder under data/shareable/scenarios/):

* nov2026          2 crews x 3 drones (the assumed fleet): MANUAL, baseline, CP-SAT month, CP-SAT weekly
* nov2026_2drones  2 crews x 2 drones: baseline, CP-SAT month, CP-SAT weekly (the recorded month used 3)
* nov2026_3teams   3 crews x 3 drones (sensitivity): MANUAL, baseline, CP-SAT month, CP-SAT weekly

Every plan is scored by the same checker, cost functions and metrics. The window
start is a hard date in the scenarios (planned date - 5 days); the window end is
soft. "CP-SAT month" solves the whole month at once, warm-started from the rule
baseline, in a child process stopped after ``--month-cap`` wall-clock seconds (with
the full travel matrix the month model has about 0.9 million variables); "CP-SAT weekly" solves one Mon-Fri week at a time (see ``rolling.py``),
each week warm-started from the baseline for that week, earlier weeks fixed.
Outputs go to reports/scheduling_nov2026/ (git-ignored): comparison table, weekly
solver status, itineraries, unscheduled jobs, every constraint breach of the
manual plans, reconstruction notes and run_metadata.json. No network access.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import platform
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from agriflight import __version__
from agriflight.scheduling.comparison import scenario_hash
from agriflight.scheduling.contracts import load_scenario
from agriflight.scheduling.month_eval import comparison_table, manual_result, plan_metrics, violations
from agriflight.scheduling.optimizer import OptimizerConfig, OptimizerOutcome, optimize, solver_version
from agriflight.scheduling.outputs import summarize_result
from agriflight.scheduling.rolling import optimize_weekly
from agriflight.scheduling.rule_baseline import build_schedule

REPO = Path(__file__).resolve().parents[1]
SCENARIOS = REPO / "data" / "shareable" / "scenarios"
FLEETS = (("2 crews x 3 drones", "nov2026", True), ("2 crews x 2 drones", "nov2026_2drones", False),
          ("3 crews x 3 drones (sensitivity)", "nov2026_3teams", True))


def _stages(stages) -> str:
    return "; ".join(f"{s['stage']} {s['status']}" for s in stages)


def _month_worker(folder, cfg, queue):
    queue.put(optimize(load_scenario(folder), cfg))


def month_with_cap(folder: Path, cfg: OptimizerConfig, cap_s: float):
    """Whole-month CP-SAT in a child process; killed after ``cap_s`` wall-clock seconds (then no result)."""
    queue = mp.get_context("spawn").Queue()
    proc = mp.get_context("spawn").Process(target=_month_worker, args=(folder, cfg, queue))
    t0 = time.perf_counter()
    proc.start()
    try:
        out = queue.get(timeout=cap_s)
    except Exception:  # queue.Empty: no result in time
        out = None
    proc.join(5)
    if proc.is_alive():
        proc.kill()
        proc.join()
    if out is None:
        out = OptimizerOutcome("none", None, "no_result_within_wall_clock_cap", solver_version=solver_version(),
                               config=cfg.__dict__, runtime_s=round(time.perf_counter() - t0, 1),
                               message=f"no result within the {cap_s:.0f} s wall-clock cap (model build, warm-start "
                                       "completion and solve together); the process was stopped")
    return out


def run_fleet(label: str, sc, folder: Path, flights, cfg: OptimizerConfig, week_cfg: OptimizerConfig,
              with_manual: bool, cap_s: float):
    runs, extra = {}, {"label": label, "scenario_id": sc.scenario_id}
    if with_manual:
        manual, notes = manual_result(sc, flights)
        runs["MANUAL"] = (summarize_result(manual), "recorded flights, reconstructed stop order")
        extra["breaches"], extra["notes"] = violations(manual), notes
    runs["Rule baseline"] = (summarize_result(build_schedule(sc)), "deterministic rule baseline")
    month = month_with_cap(folder, cfg, cap_s)
    extra["month"] = month
    if month.result is not None:
        run = summarize_result(month.result)
        ok = run.checks_passed
        runs["CP-SAT month"] = (run if ok else None,
                                f"CP-SAT {month.status_label if ok else 'REJECTED by checker'}, warm start "
                                f"({_stages(month.stages)}; {month.runtime_s:.0f} s)")
    else:
        runs["CP-SAT month"] = (None, f"CP-SAT {month.status_label}: {month.message}")
    weekly = optimize_weekly(sc, week_cfg)
    extra["weekly"] = weekly
    wrun = summarize_result(weekly.result)
    runs["CP-SAT weekly"] = (wrun if wrun.checks_passed else None,
                             f"CP-SAT weekly ({weekly.status_label}"
                             f"{'' if wrun.checks_passed else '; REJECTED by checker'}; {weekly.runtime_s:.0f} s)")
    return runs, extra


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="November 2026 scheduler evaluation on anonymised data.")
    p.add_argument("--scenarios-dir", type=Path, default=SCENARIOS)
    p.add_argument("--flights", type=Path, default=REPO / "data" / "shareable" / "flights.csv")
    p.add_argument("--time-limit", type=float, default=300.0, help="CP-SAT seconds for the whole-month solve")
    p.add_argument("--week-limit", type=float, default=60.0, help="CP-SAT seconds per week (rolling horizon)")
    p.add_argument("--month-cap", type=float, default=1800.0,
                   help="wall-clock seconds before the whole-month CP-SAT process is stopped (build + solve)")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--presolve", action="store_true",
                   help="keep CP-SAT presolve on (off by default here: on the dense full-matrix models presolve "
                        "took ~43 s per stage on one week before the warm-start hint was even loaded)")
    p.add_argument("--output-dir", type=Path, default=REPO / "reports" / "scheduling_nov2026")
    args = p.parse_args(argv)
    cfg = OptimizerConfig(time_limit_s=args.time_limit, random_seed=args.seed, num_workers=args.workers,
                          hint_from_baseline=True, presolve=args.presolve)
    week_cfg = OptimizerConfig(time_limit_s=args.week_limit, random_seed=args.seed, num_workers=args.workers,
                               hint_from_baseline=True, presolve=args.presolve)
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    flights = pd.read_csv(args.flights, dtype=str, keep_default_na=False, encoding="utf-8")
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 60)
    print(f"Solver {solver_version()}; month {cfg}; weekly {week_cfg}")

    tables, weeks, unsched, extras, hashes = [], [], [], [], {}
    for label, folder, with_manual in FLEETS:
        sc = load_scenario(args.scenarios_dir / folder)
        hashes[folder] = scenario_hash(args.scenarios_dir / folder)
        runs, extra = run_fleet(label, sc, args.scenarios_dir / folder, flights, cfg, week_cfg, with_manual,
                                args.month_cap)
        extras.append(extra)
        cols = {}
        for name, (run, status) in runs.items():
            cols[f"{name} [{folder}]"] = (plan_metrics(run, status) if run is not None else None, status)
        keys = list(next(m for m, _ in cols.values() if m is not None))
        table = comparison_table({k: (m if m is not None else {**{q: "" for q in keys}, "method / status": s})
                                  for k, (m, s) in cols.items()})
        tables.append(table)
        print(f"\n=== {label}: {sc.scenario_id}, {len(sc.jobs)} jobs, {len(sc.bundles)} bundles ===")
        print(table.to_string())
        for w in extra["weekly"].weeks:
            weeks.append({"fleet": label, **w})
        for name, (run, _) in runs.items():
            if run is None:
                continue
            for u in run.result.unassigned:
                unsched.append({"fleet": label, "plan": name, **u})
            stem = f"{folder}_{name.lower().replace(' ', '_').replace('-', '_')}"
            run.frames["itinerary"].to_csv(out / f"{stem}_itinerary.csv", index=False)
            run.frames["checks"].to_csv(out / f"{stem}_checks.csv", index=False)
        if with_manual:
            b = extra["breaches"]
            early = b[b["kind"] == "before_window_start"]
            print(f"\nManual plan breaches ({len(b)}): "
                  + (", ".join(f"{k} {n}" for k, n in b["kind"].value_counts().sort_index().items()) or "none"))
            print(f"Manual flights before the hard window start: {len(early)}")
            if len(early):
                print(early.to_string(index=False))
            b.to_csv(out / f"{folder}_manual_breaches.csv", index=False)
            extra["notes"].to_csv(out / f"{folder}_manual_reconstruction_notes.csv", index=False)
        m = extra["month"]
        print(f"\nCP-SAT month: {m.status_label}; model {m.model_size}; " + "; ".join(
            f"{s['stage']} {s['status']} obj={s['objective_value']} bound={s['best_bound']} {s['wall_time_s']} s"
            for s in m.stages))

    weeks = pd.DataFrame(weeks)
    print("\n=== CP-SAT weekly: status per week ===")
    print(weeks.to_string(index=False))
    unsched = pd.DataFrame(unsched, columns=["fleet", "plan", "job_id", "division_id", "status", "reason_codes",
                                             "detail"])
    print("\nUnscheduled jobs by fleet and plan:")
    print(unsched.groupby(["fleet", "plan"])["job_id"].apply(lambda s: ", ".join(s)).to_string()
          if len(unsched) else "none")

    pd.concat(tables, axis=1).to_csv(out / "comparison.csv")
    weeks.to_csv(out / "weekly_status.csv", index=False)
    unsched.to_csv(out / "unscheduled.csv", index=False)
    meta = {"run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "agriflight_version": __version__,
            "python": platform.python_version(), "pandas": pd.__version__, "solver": solver_version(),
            "month_config": cfg.__dict__, "month_wall_clock_cap_s": args.month_cap, "week_config": week_cfg.__dict__, "scenarios": hashes,
            "optimizer": {e["scenario_id"]: {"month": {"status_label": e["month"].status_label,
                                                       "stages": e["month"].stages,
                                                       "model_size": e["month"].model_size,
                                                       "runtime_s": e["month"].runtime_s,
                                                       "message": e["month"].message},
                                             "weekly": {"status_label": e["weekly"].status_label,
                                                        "weeks": e["weekly"].weeks,
                                                        "runtime_s": e["weekly"].runtime_s}}
                          for e in extras},
            "notice": "Anonymised data; draft plans; not dispatch authorisation; no claim of savings."}
    (out / "run_metadata.json").write_text(json.dumps(meta, indent=2, default=str), encoding="utf-8")
    print(f"\nOutputs written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
