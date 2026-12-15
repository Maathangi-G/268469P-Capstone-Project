"""Late-flight prediction on the anonymised shareable dataset.

Usage (repository root, virtual environment active, ``pip install -e ".[ml]"``):

    python scripts/run_prediction.py

Reads data/shareable/ (plan_vs_actual, farms, weather_daily) and the thresholds
in examples/utilisation/assumptions_example.json. For each plan source
(plan, tracker) it writes metrics, the confusion matrix, permutation
importance and run metadata to reports/prediction/ (git-ignored), and prints
a summary table. No network access.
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
from agriflight.prediction.evaluate import CV_SPLITS, GRIDS, SEED, TRAIN_FRACTION, evaluate
from agriflight.prediction.features import FEATURES, build_table
from agriflight.utilisation.slippage import SlipThresholds

REPO = Path(__file__).resolve().parents[1]
SOURCES = ("plan", "tracker")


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
    rule = SlipThresholds(**json.loads(args.assumptions.read_text(encoding="utf-8"))["slippage"])
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    meta = {"run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "agriflight_version": __version__, "python": platform.python_version(),
            "pandas": pd.__version__, "scikit_learn": sklearn.__version__, "seed": SEED,
            "train_fraction": TRAIN_FRACTION, "cv_splits": CV_SPLITS, "grids": GRIDS, "features": FEATURES,
            "rule_thresholds": rule.__dict__, "bootstrap_resamples": args.bootstrap, "sources": {}}
    summary = []
    for source in SOURCES:
        table = build_table(pva, farms, weather, source)
        ev = evaluate(table, rule, n_bootstrap=args.bootstrap)
        s = ev.split
        info = {"rows": len(table), "train_rows": len(s.train), "test_rows": len(s.test),
                "last_train_planned_date": s.last_train_date.date().isoformat(),
                "first_test_planned_date": s.first_test_date.date().isoformat(),
                "train_late": int(s.train["late"].sum()), "test_late": int(s.test["late"].sum()),
                "train_late_rate": round(float(s.train["late"].mean()), 4),
                "test_late_rate": round(float(s.test["late"].mean()), 4),
                "chosen_hyperparameters": ev.params, "cv_pr_auc": ev.cv_pr_auc,
                "best_model_by_training_cv": ev.best_model, "pr_auc_difference_best_minus_b1": ev.diff_vs_b1}
        meta["sources"][source] = info
        ev.results.to_csv(out / f"{source}_metrics.csv", index=False)
        ev.importance.to_csv(out / f"{source}_permutation_importance.csv", index=False)
        print(f"\n=== plan_source = {source}: {info['rows']} rows ===")
        print(f"Train: {info['train_rows']} rows, planned dates up to {info['last_train_planned_date']}, "
              f"late {info['train_late']} ({info['train_late_rate']:.1%})")
        print(f"Test:  {info['test_rows']} rows, planned dates from {info['first_test_planned_date']}, "
              f"late {info['test_late']} ({info['test_late_rate']:.1%})")
        print("Chosen hyperparameters:", ev.params, "| CV PR-AUC:", {k: round(v, 3) for k, v in ev.cv_pr_auc.items()})
        cols = ["model", "pr_auc", "pr_auc_ci_low", "pr_auc_ci_high", "pr_auc_ci_low_by_date",
                "pr_auc_ci_high_by_date", "roc_auc", "f1_late", "recall_late", "precision_late", "threshold",
                "tn", "fp", "fn", "tp"]
        print(ev.results[cols].round(3).to_string(index=False))
        d = ev.diff_vs_b1
        print(f"Best by training CV: {d['model']}; PR-AUC minus B1 = {d['observed']:+.3f} "
              f"(95% CI rows {d['ci_low']:+.3f} to {d['ci_high']:+.3f}; "
              f"by planned date {d['ci_low_by_date']:+.3f} to {d['ci_high_by_date']:+.3f})")
        print("Top permutation importance (test PR-AUC drop):")
        print(ev.importance.head(6).round(4).to_string(index=False))
        for r in ev.results.to_dict("records"):
            summary.append({"plan_source": source, **r})
    pd.DataFrame(summary).to_csv(out / "summary.csv", index=False)
    (out / "run_metadata.json").write_text(json.dumps(meta, indent=2, default=str), encoding="utf-8")
    print(f"\nOutputs written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
