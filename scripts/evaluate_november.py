"""Compare MANUAL (recorded), rule-baseline and CP-SAT plans on the November 2026 scenario.

Usage (repository root, virtual environment active, ortools installed):

    python scripts/build_november_scenario.py      # once, to (re)build the scenarios
    python scripts/evaluate_november.py --time-limit 300 --seed 42 --workers 1 --cold-also

All three plans are scored by the same checker, cost functions and metrics. The
2-drone variant is run with the baseline and CP-SAT only (the recorded month
used three drones). CP-SAT is warm-started from the rule baseline (a solution
hint, not a constraint; see ``optimizer.py``); ``--cold-also`` also runs it
without the hint on the main scenario, for the record. Outputs go to reports/scheduling_nov2026/ (git-ignored):
comparison tables, itineraries, unassigned jobs, every constraint breach of the
manual plan, the reconstruction notes and run_metadata.json. No network access.
"""

from __future__ import annotations

import argparse
import json
import platform
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from agriflight import __version__
from agriflight.scheduling.comparison import scenario_hash
from agriflight.scheduling.contracts import load_scenario
from agriflight.scheduling.month_eval import comparison_table, manual_result, plan_metrics, violations
from agriflight.scheduling.optimizer import OptimizerConfig, optimize, solver_version
from agriflight.scheduling.outputs import summarize_result
from agriflight.scheduling.rule_baseline import build_schedule

REPO = Path(__file__).resolve().parents[1]
SCENARIOS = REPO / "data" / "shareable" / "scenarios"


def _optimizer(scenario, cfg):
    out = optimize(scenario, cfg)
    run = summarize_result(out.result) if out.result is not None else None
    stages = "; ".join(f"{s['stage']} {s['status']}" for s in out.stages)
    if run is not None and not run.checks_passed:
        return out, None, f"CP-SAT result REJECTED by the checker ({stages})"
    start = "warm start from baseline" if cfg.hint_from_baseline else "cold start"
    return out, run, f"CP-SAT {out.status_label}, {start} ({stages}; {out.runtime_s:.0f} s)"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="November 2026 scheduler evaluation on anonymised data.")
    p.add_argument("--scenario", type=Path, default=SCENARIOS / "nov2026")
    p.add_argument("--variant", type=Path, default=SCENARIOS / "nov2026_2drones")
    p.add_argument("--flights", type=Path, default=REPO / "data" / "shareable" / "flights.csv")
    p.add_argument("--time-limit", type=float, default=300.0, help="total CP-SAT seconds per scenario")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--no-warm-start", action="store_true", help="do not hint CP-SAT with the baseline")
    p.add_argument("--cold-also", action="store_true", help="also run CP-SAT without the hint (main scenario)")
    p.add_argument("--output-dir", type=Path, default=REPO / "reports" / "scheduling_nov2026")
    args = p.parse_args(argv)
    cfg = OptimizerConfig(time_limit_s=args.time_limit, random_seed=args.seed, num_workers=args.workers,
                          hint_from_baseline=not args.no_warm_start)
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    flights = pd.read_csv(args.flights, dtype=str, keep_default_na=False, encoding="utf-8")

    sc = load_scenario(args.scenario)
    manual, notes = manual_result(sc, flights)
    runs = {"MANUAL (recorded)": (summarize_result(manual), "recorded flights, reconstructed stop order")}
    t0 = time.perf_counter()
    runs["Rule baseline"] = (summarize_result(build_schedule(sc)),
                             f"deterministic rule baseline ({time.perf_counter() - t0:.1f} s)")
    opt, opt_run, opt_status = _optimizer(sc, cfg)
    if opt_run is not None:
        runs["CP-SAT"] = (opt_run, opt_status)
    cold = None
    if args.cold_also and cfg.hint_from_baseline:
        cold_cfg = OptimizerConfig(time_limit_s=args.time_limit, random_seed=args.seed, num_workers=args.workers)
        cold, cold_run, cold_status = _optimizer(sc, cold_cfg)
        if cold_run is not None:
            runs["CP-SAT, cold start"] = (cold_run, cold_status)

    sc2 = load_scenario(args.variant)
    runs2 = {"Rule baseline, 2 drones": (summarize_result(build_schedule(sc2)), "deterministic rule baseline")}
    opt2, opt2_run, opt2_status = _optimizer(sc2, cfg)
    if opt2_run is not None:
        runs2["CP-SAT, 2 drones"] = (opt2_run, opt2_status)

    table = comparison_table({k: plan_metrics(r, s) for k, (r, s) in {**runs, **runs2}.items()})
    if opt_run is None:
        table["CP-SAT"] = ""
        table.loc["method / status", "CP-SAT"] = opt_status
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 70)
    print(f"Scenario {sc.scenario_id}: {len(sc.jobs)} jobs; solver {solver_version()}; {cfg}")
    print(table.to_string())

    unsched = []
    for name, (run, _) in {**runs, **runs2}.items():
        for u in run.result.unassigned:
            unsched.append({"plan": name, **u})
    unsched = pd.DataFrame(unsched, columns=["plan", "job_id", "division_id", "status", "reason_codes", "detail"])
    print("\nUnscheduled jobs by plan:")
    print(unsched.groupby("plan")["job_id"].apply(lambda s: ", ".join(s)).to_string() if len(unsched) else "none")
    three = {n: set(r.result.assignments) for n, (r, _) in runs.items() if n != "MANUAL (recorded)"}
    for n2, (r2, _) in runs2.items():
        n3 = n2.replace(", 2 drones", "")
        if n3 in three:
            lost = sorted(three[n3] - set(r2.result.assignments))
            print(f"{n2}: jobs scheduled with 3 drones but not with 2: {', '.join(lost) or 'none'}")

    breaches = violations(manual)
    print(f"\nManual plan constraint breaches ({len(breaches)}):")
    print(breaches.to_string(index=False) if len(breaches) else "none")
    print("\nManual reconstruction notes:")
    print(notes.to_string(index=False) if len(notes) else "none")
    print("\nSolver stages:")
    for label, o in (("3 drones", opt), ("2 drones", opt2), ("3 drones, cold start", cold)):
        if o is None:
            continue
        print(f"  {label}: {o.status_label}; model {o.model_size}; " + "; ".join(
            f"{s['stage']} {s['status']} obj={s['objective_value']} bound={s['best_bound']} {s['wall_time_s']} s"
            for s in o.stages))

    table.to_csv(out / "comparison.csv")
    unsched.to_csv(out / "unscheduled.csv", index=False)
    breaches.to_csv(out / "manual_breaches.csv", index=False)
    notes.to_csv(out / "manual_reconstruction_notes.csv", index=False)
    for name, (run, _) in {**runs, **runs2}.items():
        stem = name.lower().replace(" ", "_").replace(",", "").replace("(", "").replace(")", "")
        run.frames["itinerary"].to_csv(out / f"{stem}_itinerary.csv", index=False)
        run.frames["checks"].to_csv(out / f"{stem}_checks.csv", index=False)
    meta = {"run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "agriflight_version": __version__,
            "python": platform.python_version(), "pandas": pd.__version__, "solver": solver_version(),
            "config": cfg.__dict__,
            "scenarios": {str(f.name): scenario_hash(f) for f in (args.scenario, args.variant)},
            "optimizer": {k: {"status_label": o.status_label, "stages": o.stages, "model_size": o.model_size,
                              "runtime_s": o.runtime_s, "message": o.message} for k, o in
                          (("3_drones", opt), ("2_drones", opt2), ("3_drones_cold", cold)) if o is not None},
            "notice": "Anonymised data; draft plans; not dispatch authorisation; no claim of savings."}
    (out / "run_metadata.json").write_text(json.dumps(meta, indent=2, default=str), encoding="utf-8")
    print(f"\nOutputs written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
