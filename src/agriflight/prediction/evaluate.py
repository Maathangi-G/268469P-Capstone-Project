"""Time-ordered evaluation of late-flight classifiers.

* Split: the earliest ~70% of rows by planned date train, the rest test. All
  rows of the cut-off date stay in training, so no planned date is in both.
* Tuning: ``GridSearchCV`` with ``TimeSeriesSplit`` inside the training set,
  scored by average precision (PR-AUC).
* Threshold: chosen to maximise F1 on out-of-fold training predictions (the
  same time-series folds). The test set is never used for any choice.
* Models: B0 majority class; B1 the existing weather rule (late when rain or
  wind is at or above the heavy thresholds); M1 logistic regression; M2
  histogram gradient boosting.
* Post hoc: B2 "late if the farm is in an overnight group". It was suggested
  after the stage-7 results were seen, so it is reported for comparison only and
  never used for model selection, tuning or thresholds.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from agriflight.prediction.features import FEATURES, TARGET
from agriflight.utilisation.slippage import DONE_LATER, R_HEAVY, SlipThresholds, likely_reason

SEED = 42
TRAIN_FRACTION = 0.7
CV_SPLITS = 4
BOOTSTRAP = 2000
MIN_LATE = 5          # late flights needed in each of train and test to evaluate at all
B2 = "B2_overnight_group_post_hoc"
LEARNED = ("M1_logistic", "M2_hist_gradient_boosting")
GRIDS = {
    # alpha = 1/C (scikit-learn 1.10 replaces C): C in {0.01, 0.1, 1, 10}.
    "M1_logistic": {"clf__alpha": [100.0, 10.0, 1.0, 0.1]},
    "M2_hist_gradient_boosting": {"learning_rate": [0.05, 0.1], "max_depth": [2, 3],
                                  "max_iter": [100, 300]},
}


@dataclass
class Split:
    train: pd.DataFrame
    test: pd.DataFrame
    last_train_date: pd.Timestamp
    first_test_date: pd.Timestamp


def time_split(table: pd.DataFrame, fraction: float = TRAIN_FRACTION) -> Split:
    """Earliest ``fraction`` of rows by planned date to train; whole dates are never split."""
    t = table.sort_values(["planned_date", "farm_code"], kind="mergesort").reset_index(drop=True)
    if len(t) < 10:
        raise ValueError("too few rows to split")
    cut = t["planned_date"].iloc[int(np.ceil(fraction * len(t))) - 1]
    train, test = t[t["planned_date"] <= cut], t[t["planned_date"] > cut]
    if test.empty:
        raise ValueError("no rows after the cut-off date")
    return Split(train.reset_index(drop=True), test.reset_index(drop=True), cut, test["planned_date"].min())


def weather_rule_scores(frame: pd.DataFrame, t: SlipThresholds) -> np.ndarray:
    """B1: 1 where the slippage rule would call a late flight 'heavy rain/wind', else 0."""
    return np.array([1.0 if likely_reason(DONE_LATER, r, w, t) == R_HEAVY else 0.0
                     for r, w in zip(frame["precip"], frame["windspeed"])])


def candidate_models() -> dict:
    return {
        "M1_logistic": Pipeline([
            ("impute", SimpleImputer(strategy="median", keep_empty_features=True)),
            ("scale", StandardScaler()),
            ("clf", LogisticRegression(class_weight="balanced", max_iter=5000, random_state=SEED))]),
        "M2_hist_gradient_boosting": HistGradientBoostingClassifier(random_state=SEED),
    }


def best_f1_threshold(y: np.ndarray, scores: np.ndarray) -> float:
    """Threshold maximising F1 (ties -> higher threshold); 0.5 when there are no positives."""
    y, scores = np.asarray(y), np.asarray(scores)
    if y.sum() == 0 or len(np.unique(scores)) == 0:
        return 0.5
    best_t, best_f = 0.5, -1.0
    for thr in np.unique(scores):
        f = f1_score(y, scores >= thr, zero_division=0)
        if f > best_f or (f == best_f and thr > best_t):
            best_t, best_f = float(thr), f
    return best_t


def out_of_fold_scores(model, X: pd.DataFrame, y: pd.Series, splits: int = CV_SPLITS):
    """Scores for the validation part of each time-series fold (earliest block never scored)."""
    idx, scores = [], []
    for tr, va in TimeSeriesSplit(n_splits=splits).split(X):
        if y.iloc[tr].nunique() < 2:
            continue
        m = clone(model).fit(X.iloc[tr], y.iloc[tr])
        idx.extend(va)
        scores.extend(m.predict_proba(X.iloc[va])[:, 1])
    return np.array(idx, dtype=int), np.array(scores)


def bootstrap_pr_auc(y: np.ndarray, scores: dict[str, np.ndarray], n: int = BOOTSTRAP,
                     seed: int = SEED, groups: np.ndarray | None = None) -> dict[str, list[float]]:
    """Paired bootstrap of the test set: PR-AUC samples for every model.

    With ``groups`` (e.g. planned dates), whole groups are resampled, which allows for
    flights on the same day not being independent. Resamples without a positive are skipped.
    """
    rng = np.random.default_rng(seed)
    y = np.asarray(y)
    out = {k: [] for k in scores}
    if groups is not None:
        codes, members = np.unique(np.asarray(groups), return_inverse=True)
        by_group = [np.flatnonzero(members == g) for g in range(len(codes))]
    for _ in range(n):
        if groups is None:
            i = rng.integers(0, len(y), len(y))
        else:
            i = np.concatenate([by_group[g] for g in rng.integers(0, len(by_group), len(by_group))])
        if y[i].sum() == 0:
            continue
        for k, s in scores.items():
            out[k].append(average_precision_score(y[i], np.asarray(s)[i]))
    return out


def metrics(y: np.ndarray, scores: np.ndarray, threshold: float) -> dict:
    pred = (np.asarray(scores) >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    both = len(np.unique(y)) == 2
    return {"pr_auc": average_precision_score(y, scores) if y.sum() else np.nan,
            "roc_auc": roc_auc_score(y, scores) if both else np.nan,
            "f1_late": f1_score(y, pred, zero_division=0), "recall_late": recall_score(y, pred, zero_division=0),
            "precision_late": precision_score(y, pred, zero_division=0), "threshold": threshold,
            "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)}


@dataclass
class Evaluation:
    split: Split
    results: pd.DataFrame
    params: dict
    cv_pr_auc: dict
    pr_auc_ci: dict
    best_model: str
    diff_vs_b1: dict
    importance: pd.DataFrame
    diff_vs_b2: dict = field(default_factory=dict)
    test_scores: dict = field(repr=False, default_factory=dict)


def evaluate(table: pd.DataFrame, rule: SlipThresholds, n_bootstrap: int = BOOTSTRAP,
             n_repeats: int = 30) -> Evaluation:
    split = time_split(table)
    for part, name in ((split.train, "training"), (split.test, "test")):
        if int(part[TARGET].sum()) < MIN_LATE:
            raise ValueError(f"fewer than {MIN_LATE} late flights in the {name} set")
    X_tr, y_tr = split.train[FEATURES], split.train[TARGET]
    X_te, y_te = split.test[FEATURES], split.test[TARGET].to_numpy()

    scores, thresholds, params, cv_scores, fitted = {}, {}, {}, {}, {}
    b0 = DummyClassifier(strategy="most_frequent").fit(X_tr, y_tr)
    scores["B0_majority"] = b0.predict_proba(X_te)[:, 1] if len(b0.classes_) == 2 else np.zeros(len(y_te))
    thresholds["B0_majority"] = 0.5
    scores["B1_weather_rule"] = weather_rule_scores(split.test, rule)
    thresholds["B1_weather_rule"] = 0.5
    has_b2 = "overnight_group" in split.test and split.test["overnight_group"].notna().all()
    if has_b2:
        scores[B2] = split.test["overnight_group"].to_numpy(dtype=float)
        thresholds[B2] = 0.5

    for name, model in candidate_models().items():
        search = GridSearchCV(model, GRIDS[name], cv=TimeSeriesSplit(n_splits=CV_SPLITS),
                              scoring="average_precision", error_score=np.nan).fit(X_tr, y_tr)
        params[name] = {k.replace("clf__", ""): v for k, v in search.best_params_.items()}
        if "alpha" in params[name]:
            params[name]["equivalent_C"] = 1.0 / params[name]["alpha"]
        cv_scores[name] = float(search.best_score_)
        idx, oof = out_of_fold_scores(search.best_estimator_, X_tr, y_tr)
        thresholds[name] = best_f1_threshold(y_tr.iloc[idx].to_numpy(), oof)
        fitted[name] = search.best_estimator_
        scores[name] = search.best_estimator_.predict_proba(X_te)[:, 1]

    rows = [{"model": k, **metrics(y_te, s, thresholds[k])} for k, s in scores.items()]
    results = pd.DataFrame(rows)
    def pct(v):
        return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] if len(v) else [np.nan, np.nan]

    boot = bootstrap_pr_auc(y_te, scores, n_bootstrap)
    boot_day = bootstrap_pr_auc(y_te, scores, n_bootstrap, groups=split.test["planned_date"].to_numpy())
    ci = {k: pct(v) for k, v in boot.items()}
    ci_day = {k: pct(v) for k, v in boot_day.items()}
    results["pr_auc_ci_low"] = results["model"].map(lambda m: ci[m][0])
    results["pr_auc_ci_high"] = results["model"].map(lambda m: ci[m][1])
    results["pr_auc_ci_low_by_date"] = results["model"].map(lambda m: ci_day[m][0])
    results["pr_auc_ci_high_by_date"] = results["model"].map(lambda m: ci_day[m][1])

    observed = results.set_index("model")["pr_auc"]

    def paired(model: str, base: str) -> dict:
        d = np.array(boot[model]) - np.array(boot[base])
        d_day = np.array(boot_day[model]) - np.array(boot_day[base])
        return {"model": model, "baseline": base, "observed": float(observed[model] - observed[base]),
                "ci_low": pct(d)[0], "ci_high": pct(d)[1], "ci_low_by_date": pct(d_day)[0],
                "ci_high_by_date": pct(d_day)[1]}

    # Chosen on training CV only; B2 is never a candidate.
    best = max(cv_scores, key=lambda k: (np.nan_to_num(cv_scores[k], nan=-1.0), k))
    diff = paired(best, "B1_weather_rule")
    diff_b2 = {m: paired(m, B2) for m in LEARNED} if has_b2 else {}
    pi = permutation_importance(fitted[best], X_te, y_te, scoring="average_precision",
                                n_repeats=n_repeats, random_state=SEED)
    imp = (pd.DataFrame({"feature": FEATURES, "importance_mean": pi.importances_mean,
                         "importance_std": pi.importances_std})
           .sort_values("importance_mean", ascending=False).reset_index(drop=True))
    return Evaluation(split, results, params, cv_scores, ci, best, diff, imp, diff_b2, scores)
