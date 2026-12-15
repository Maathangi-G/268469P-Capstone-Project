"""Late-flight prediction on the anonymised shareable dataset.

Usage (repository root, virtual environment active, ``pip install -e ".[ml]"``):

    python scripts/run_prediction.py

Reads data/shareable/ (plan_vs_actual, farms, farm_groups, weather_daily) and the
thresholds in examples/utilisation/assumptions_example.json. For each plan source
(plan, tracker) and each late definition (slip > 0, 2, 5 days) it writes metrics,
the confusion matrix, permutation importance and run metadata to
reports/prediction/ (git-ignored), and prints the tables. No network access.

slip > 0 is the primary, pre-registered result (file names ``{source}_metrics.csv``).
slip > 2 and slip > 5 are sensitivity analyses (``{source}_slip_gt{k}_metrics.csv``).
B2 (late if the farm is in an overnight group) is a post-hoc baseline: it is reported
for comparison only and never used for model selection.
"""

from __future__ import annotations

import argparse
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import sklearn

from agriflight import __version__
from agriflight.prediction.checks import trip_length_artefact
from agriflight.prediction.evaluate import B2, CV_SPLITS, GRIDS, SEED, TRAIN_FRACTION, evaluate
from agriflight.prediction.features import FEATURES, build_table
from agriflight.utilisation.slippage import SlipThresholds

REPO = Path(__file__).resolve().parents[1]
SOURCES = ("plan", "tracker")
SLIP_THRESHOLDS = (0, 2, 5)      # late = slip_days > k; 0 is primary, 5 = the cadence window
PRIMARY = 0


def _label(k: int) -> str:
    return "primary (pre-registered)" if k == PRIMARY else "sensitivity analysis"


def _diff_text(d: dict) -> str:
    return (f"{d['model']} minus {d['baseline']} = {d['observed']:+.3f} "
            f"(95% CI rows {d['ci_low']:+.3f} to {d['ci_high']:+.3f}; "
            f"by planned date {d['ci_low_by_date']:+.3f} to {d['ci_high_by_date']:+.3f})")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Late-flight prediction (time-based evaluation).")
    p.add_argument("--shareable-dir", type=Path, default=REPO / "data" / "shareable")
    p.add_argument("--assumptions", type=Path, default=REPO / "examples" / "utilisation" / "assumptions_example.json")
    p.add_argument("--output-dir", type=Path, default=REPO / "reports" / "prediction")
    p.add_argument("--bootstrap", type=int, default=2000)
    args = p.parse_args(argv)

    def csv(name: str) -> pd.DataFrame:
        return pd.read_csv(args.shareable_dir / name, dtype=str, keep_default_na=False, encoding="utf-8")

    pva, farms, weather = csv("plan_vs_actual.csv"), csv("farms.csv"), csv("weather_daily.csv")
    groups = csv("farm_groups.csv")
    rule = SlipThresholds(**json.loads(args.assumptions.read_text(encoding="utf-8"))["slippage"])
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    meta = {"run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "agriflight_version": __version__, "python": platform.python_version(),
            "pandas": pd.__version__, "scikit_learn": sklearn.__version__, "seed": SEED,
            "train_fraction": TRAIN_FRACTION, "cv_splits": CV_SPLITS, "grids": GRIDS, "features": FEATURES,
            "rule_thresholds": rule.__dict__, "bootstrap_resamples": args.bootstrap,
            "slip_thresholds": SLIP_THRESHOLDS, "primary_slip_threshold": PRIMARY,
            "post_hoc_baseline": B2, "sources": {}}
    summary, artefacts = [], []
    cols = ["model", "pr_auc", "pr_auc_ci_low", "pr_auc_ci_high", "pr_auc_ci_low_by_date",
            "pr_auc_ci_high_by_date", "roc_auc", "f1_late", "recall_late", "precision_late", "threshold",
            "tn", "fp", "fn", "tp"]
    for source in SOURCES:
        meta["sources"][source] = {}
        for k in SLIP_THRESHOLDS:
            table = build_table(pva, farms, weather, source, farm_groups=groups, late_after_days=k)
            key, stem = f"slip_gt_{k}", (source if k == PRIMARY else f"{source}_slip_gt{k}")
            print(f"\n=== plan_source = {source}; late = slip > {k} days; {_label(k)}: {len(table)} rows ===")
            try:
                ev = evaluate(table, rule, n_bootstrap=args.bootstrap)
            except ValueError as exc:
                print("Not evaluated:", exc)
                meta["sources"][source][key] = {"analysis": _label(k), "not_evaluated": str(exc)}
                continue
            s = ev.split
            info = {"analysis": _label(k), "rows": len(table), "train_rows": len(s.train),
                    "test_rows": len(s.test),
                    "last_train_planned_date": s.last_train_date.date().isoformat(),
                    "first_test_planned_date": s.first_test_date.date().isoformat(),
                    "train_late": int(s.train["late"].sum()), "test_late": int(s.test["late"].sum()),
                    "train_late_rate": round(float(s.train["late"].mean()), 4),
                    "test_late_rate": round(float(s.test["late"].mean()), 4),
                    "chosen_hyperparameters": ev.params, "cv_pr_auc": ev.cv_pr_auc,
                    "best_model_by_training_cv": ev.best_model, "pr_auc_difference_best_minus_b1": ev.diff_vs_b1,
                    "pr_auc_difference_vs_b2_post_hoc": ev.diff_vs_b2}
            meta["sources"][source][key] = info
            ev.results.to_csv(out / f"{stem}_metrics.csv", index=False)
            ev.importance.to_csv(out / f"{stem}_permutation_importance.csv", index=False)
            print(f"Train: {info['train_rows']} rows, planned dates up to {info['last_train_planned_date']}, "
                  f"late {info['train_late']} ({info['train_late_rate']:.1%})")
            print(f"Test:  {info['test_rows']} rows, planned dates from {info['first_test_planned_date']}, "
                  f"late {info['test_late']} ({info['test_late_rate']:.1%})")
            print("Chosen hyperparameters:", ev.params, "| CV PR-AUC:",
                  {m: round(v, 3) for m, v in ev.cv_pr_auc.items()})
            print(ev.results[cols].round(3).to_string(index=False))
            print(f"Best by training CV: {_diff_text(ev.diff_vs_b1)}")
            for d in ev.diff_vs_b2.values():
                print(f"Post hoc: {_diff_text(d)}")
            print("Top permutation importance (test PR-AUC drop):")
            print(ev.importance.head(6).round(4).to_string(index=False))
            for r in ev.results.to_dict("records"):
                summary.append({"plan_source": source, "late_definition": f"slip > {k}",
                                "analysis": _label(k), **r})
        art = trip_length_artefact(build_table(pva, farms, weather, source, farm_groups=groups))
        art.insert(0, "plan_source", source)
        artefacts.append(art)
        print(f"\nMulti-day trip artefact, {source} (late = slip > 0; within trip = slip <= trip_days - 1):")
        print(art.drop(columns="plan_source").round(3).to_string(index=False))
    pd.concat(artefacts, ignore_index=True).to_csv(out / "trip_length_artefact.csv", index=False)
    pd.DataFrame(summary).to_csv(out / "summary.csv", index=False)
    (out / "run_metadata.json").write_text(json.dumps(meta, indent=2, default=str), encoding="utf-8")
    print(f"\nOutputs written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
