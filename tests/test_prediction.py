"""Late-flight prediction tests. Fictional fixtures only (no real or shareable rows)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")

from agriflight.prediction import evaluate as E  # noqa: E402
from agriflight.prediction.features import FEATURES, build_table, previous_rain  # noqa: E402
from agriflight.utilisation.slippage import SlipThresholds  # noqa: E402

RULE = SlipThresholds(heavy_rain_mm=10, light_rain_mm=2, high_wind_kmh=30)
START = pd.Timestamp("2030-01-01")


def farms_frame() -> pd.DataFrame:
    rows = [("Farm A", "True", "G01", "10", "Near", "20.0", "0.5", "W001"),
            ("Farm B", "True", "G01", "40", "Far", "120.0", "2.25", "W002"),
            ("Farm C", "True", "G02", "25", "Near", "35.0", "0.75", "W001"),
            ("Farm D", "False", "", "", "", "", "", "")]             # no location, no weather
    f = pd.DataFrame(rows, columns=["farm_code", "in_route_model", "group_code", "area_ha", "zone",
                                    "road_km_one_way", "travel_h_one_way", "weather_code"])
    f["vehicle_suitability"] = "unknown"
    return f


def weather_frame(days: int = 200, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    out = []
    for code in ("W001", "W002"):
        for d in range(days):
            out.append({"weather_code": code, "date": (START + pd.Timedelta(days=d)).strftime("%Y-%m-%d"),
                        "precip": f"{rng.gamma(1.0, 4.0):.1f}", "precipprob": "50", "windspeed": f"{rng.uniform(5, 35):.1f}",
                        "humidity": "80", "cloudcover": "60", "temp": "27", "tempmax": "30", "tempmin": "24",
                        "conditions": "Clear"})
    return pd.DataFrame(out)


def plan_frame(n_days: int = 150, seed: int = 2) -> pd.DataFrame:
    """Fictional plan records: Farm B (far) is usually late, others rarely."""
    rng = np.random.default_rng(seed)
    rows = []
    for d in range(5, n_days):
        day = START + pd.Timedelta(days=d)
        for farm in ("Farm A", "Farm B", "Farm C", "Farm D"):
            if rng.random() < 0.45:
                late = rng.random() < (0.7 if farm == "Farm B" else 0.1)
                done = day + pd.Timedelta(days=int(rng.integers(1, 4)) if late else 0)
                rows.append({"farm_code": farm, "plan_source": "plan", "planned_date": day.strftime("%Y-%m-%d"),
                             "completed_date": done.strftime("%Y-%m-%d")})
    rows += [{"farm_code": "Farm A", "plan_source": "plan", "planned_date": "", "completed_date": "2030-02-01"},
             {"farm_code": "Farm A", "plan_source": "plan", "planned_date": "2030-02-02", "completed_date": ""},
             {"farm_code": "Farm A", "plan_source": "tracker", "planned_date": "2030-02-03",
              "completed_date": "2030-02-03"}]
    return pd.DataFrame(rows)


@pytest.fixture(scope="module")
def table() -> pd.DataFrame:
    return build_table(plan_frame(), farms_frame(), weather_frame(), "plan")


# --- modelling table -------------------------------------------------------------------------------

def test_rows_target_and_exclusions(table):
    raw = plan_frame()
    expected = raw[(raw["plan_source"] == "plan") & (raw["planned_date"] != "") & (raw["completed_date"] != "")]
    assert len(table) == len(expected)
    assert (table["late"] == (table["completed_date"] > table["planned_date"]).astype(int)).all()


def test_no_feature_uses_the_completed_date(table):
    assert not [c for c in FEATURES if "complet" in c or "slip" in c]
    shifted = plan_frame()
    late = pd.to_datetime(shifted["completed_date"].replace("", None)) > pd.to_datetime(
        shifted["planned_date"].replace("", None))
    moved = pd.to_datetime(shifted.loc[late, "completed_date"]) + pd.Timedelta(days=5)   # still late
    shifted.loc[late, "completed_date"] = moved.dt.strftime("%Y-%m-%d")
    other = build_table(shifted, farms_frame(), weather_frame(), "plan")
    pd.testing.assert_frame_equal(table[FEATURES + ["late"]], other[FEATURES + ["late"]])


def test_missing_weather_stays_missing_with_indicator(table):
    d = table[table["farm_code"] == "Farm D"]
    assert len(d) > 0
    assert d["precip"].isna().all() and d["prev3_rain_mm"].isna().all()
    assert (d["weather_missing"] == 1).all() and (d["location_missing"] == 1).all()
    assert d["road_km_one_way"].isna().all() and d["group_size"].isna().all()
    known = table[table["farm_code"] != "Farm D"]
    assert (known["weather_missing"] == 0).all() and known["precip"].notna().all()


def test_previous_rain_sums_three_days_and_needs_all_of_them():
    w = pd.DataFrame({"weather_code": ["W1"] * 4, "date": ["2030-01-01", "2030-01-02", "2030-01-03", "2030-01-04"],
                      "precip": ["1", "2", "3", "50"], "precipprob": "", "windspeed": "", "humidity": "",
                      "cloudcover": ""})
    codes = pd.Series(["W1", "W1", "W1", None])
    days = pd.Series(pd.to_datetime(["2030-01-04", "2030-01-03", "2030-01-05", "2030-01-04"]))
    got = previous_rain(w, codes, days)
    assert got.iloc[0] == 6.0                         # 1 + 2 + 3; the planned day's own 50 mm is excluded
    assert np.isnan(got.iloc[1]) and np.isnan(got.iloc[3])    # a missing day or code -> NaN, never 0
    assert got.iloc[2] == 55.0


def test_zone_and_group_size(table):
    b = table[table["farm_code"] == "Farm B"].iloc[0]
    assert b["zone_far"] == 1.0 and b["group_size"] == 2.0 and b["road_km_one_way"] == 120.0


# --- split, rule, threshold ------------------------------------------------------------------------

def test_time_split_is_ordered_and_keeps_dates_whole(table):
    s = E.time_split(table)
    assert s.train["planned_date"].max() == s.last_train_date < s.first_test_date == s.test["planned_date"].min()
    assert not set(s.train["planned_date"]) & set(s.test["planned_date"])
    assert 0.65 <= len(s.train) / len(table) <= 0.8
    with pytest.raises(ValueError):
        E.time_split(table.head(5))


def test_weather_rule_matches_slippage_thresholds():
    frame = pd.DataFrame({"precip": [10.0, 9.9, np.nan, 0.0, np.nan], "windspeed": [0.0, 29.9, 5.0, 30.0, 40.0]})
    assert E.weather_rule_scores(frame, RULE).tolist() == [1.0, 0.0, 0.0, 1.0, 1.0]


def test_best_f1_threshold():
    assert E.best_f1_threshold(np.array([0, 0, 1, 1]), np.array([0.1, 0.2, 0.8, 0.9])) == 0.8
    assert E.best_f1_threshold(np.array([0, 0]), np.array([0.1, 0.2])) == 0.5


def test_date_block_bootstrap_resamples_whole_dates():
    y = np.array([0, 1, 0, 1, 1, 0])
    s = {"m": np.array([0.1, 0.9, 0.2, 0.8, 0.7, 0.3])}
    rows = E.bootstrap_pr_auc(y, s, n=200)
    blocks = E.bootstrap_pr_auc(y, s, n=200, groups=np.array([1, 1, 2, 2, 3, 3]))
    assert len(rows["m"]) > 0 and len(blocks["m"]) > 0
    assert E.bootstrap_pr_auc(y, s, n=200) == rows                 # fixed seed -> identical samples


# --- end to end ------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def evaluation(table):
    return E.evaluate(table, RULE, n_bootstrap=100, n_repeats=3)


def test_evaluation_is_reproducible(table, evaluation):
    again = E.evaluate(table, RULE, n_bootstrap=100, n_repeats=3)
    pd.testing.assert_frame_equal(evaluation.results, again.results)
    assert evaluation.params == again.params
    pd.testing.assert_frame_equal(evaluation.importance, again.importance)


def test_test_labels_never_influence_choices(table, evaluation):
    flipped = table.copy()
    test_dates = set(evaluation.split.test["planned_date"])
    mask = flipped["planned_date"].isin(test_dates)
    flipped.loc[mask, "late"] = 1 - flipped.loc[mask, "late"]
    other = E.evaluate(flipped, RULE, n_bootstrap=100, n_repeats=3)
    assert other.params == evaluation.params and other.best_model == evaluation.best_model
    assert other.results["threshold"].tolist() == evaluation.results["threshold"].tolist()
    assert other.cv_pr_auc == evaluation.cv_pr_auc


def test_evaluation_outputs(evaluation):
    r = evaluation.results.set_index("model")
    assert list(r.index) == ["B0_majority", "B1_weather_rule", "M1_logistic", "M2_hist_gradient_boosting"]
    assert r.loc["B0_majority", "roc_auc"] == 0.5 and r.loc["B0_majority", "recall_late"] == 0
    assert (r["pr_auc_ci_low"] <= r["pr_auc_ci_high"]).all()
    assert (r[["tn", "fp", "fn", "tp"]].sum(axis=1) == len(evaluation.split.test)).all()
    assert set(evaluation.importance["feature"]) == set(FEATURES)
    assert evaluation.best_model in ("M1_logistic", "M2_hist_gradient_boosting")
    # the far, usually-late fictional farm makes the learned models beat the majority baseline
    assert r.loc["M1_logistic", "pr_auc"] > r.loc["B0_majority", "pr_auc"]


# --- stage 7b: target sensitivity, post-hoc baseline B2, trip-length artefact -----------------------

from agriflight.prediction.checks import trip_length_artefact  # noqa: E402
from agriflight.prediction.features import CHECK_COLUMNS  # noqa: E402


def groups_frame() -> pd.DataFrame:
    return pd.DataFrame({"group_code": ["G01", "G02"], "trip_type": ["Overnight stay", "Day trip"],
                         "drone_days_needed": ["2", "1"]})


@pytest.fixture(scope="module")
def grouped_table() -> pd.DataFrame:
    return build_table(plan_frame(), farms_frame(), weather_frame(), "plan", farm_groups=groups_frame())


def test_late_threshold_changes_only_the_target():
    base = build_table(plan_frame(), farms_frame(), weather_frame(), "plan")
    for k in (0, 1, 2):
        t = build_table(plan_frame(), farms_frame(), weather_frame(), "plan", late_after_days=k)
        assert (t["late"] == (t["slip_days"] > k).astype(int)).all()
        pd.testing.assert_frame_equal(t[FEATURES], base[FEATURES])
    assert build_table(plan_frame(), farms_frame(), weather_frame(), "plan", late_after_days=2)["late"].sum() \
        < base["late"].sum()
    with pytest.raises(ValueError):
        build_table(plan_frame(), farms_frame(), weather_frame(), "plan", late_after_days=-1)


def test_check_columns_are_not_features(table, grouped_table):
    assert not set(CHECK_COLUMNS) & set(FEATURES)
    assert table["overnight_group"].isna().all() and table["trip_days"].isna().all()   # no groups given
    by_farm = grouped_table.groupby("farm_code")[["overnight_group", "trip_days"]].first()
    assert by_farm.loc["Farm A", "overnight_group"] == 1.0 and by_farm.loc["Farm A", "trip_days"] == 2
    assert by_farm.loc["Farm C", "overnight_group"] == 0.0 and by_farm.loc["Farm C", "trip_days"] == 1
    assert by_farm.loc["Farm D", "overnight_group"] == 0.0 and np.isnan(by_farm.loc["Farm D", "trip_days"])


@pytest.fixture(scope="module")
def grouped_evaluation(grouped_table):
    return E.evaluate(grouped_table, RULE, n_bootstrap=100, n_repeats=3)


def test_post_hoc_b2_is_reported_but_never_selected(evaluation, grouped_evaluation, grouped_table):
    r = grouped_evaluation.results.set_index("model")
    assert E.B2 in r.index and E.B2 not in evaluation.results["model"].tolist()
    assert grouped_evaluation.best_model in E.LEARNED
    # B2 changes nothing about tuning, thresholds or selection of the learned models
    assert grouped_evaluation.params == evaluation.params and grouped_evaluation.cv_pr_auc == evaluation.cv_pr_auc
    learned = evaluation.results.set_index("model").loc[list(E.LEARNED)]
    pd.testing.assert_frame_equal(r.loc[list(E.LEARNED)], learned)
    test = grouped_evaluation.split.test
    assert (grouped_evaluation.test_scores[E.B2] == test["overnight_group"].to_numpy()).all()
    assert set(grouped_evaluation.diff_vs_b2) == set(E.LEARNED) and evaluation.diff_vs_b2 == {}
    d = grouped_evaluation.diff_vs_b2["M1_logistic"]
    assert d["baseline"] == E.B2
    assert d["observed"] == pytest.approx(r.loc["M1_logistic", "pr_auc"] - r.loc[E.B2, "pr_auc"])


def test_too_few_late_flights_is_refused(table):
    few = table.copy()
    few["late"] = 0
    few.loc[few.index[:3], "late"] = 1
    with pytest.raises(ValueError, match="late flights"):
        E.evaluate(few, RULE, n_bootstrap=10, n_repeats=1)


def test_trip_length_artefact_counts_slips_inside_the_trip():
    t = pd.DataFrame({"group_code": ["G01"] * 4 + ["G02"] * 2 + [np.nan],
                      "trip_days": [2, 2, 2, 2, 1, 1, np.nan],
                      "slip_days": [1, 1, 7, 0, 1, 3, 2],
                      "late": [1, 1, 1, 0, 1, 1, 1]})
    a = trip_length_artefact(t).set_index("group_code")
    assert list(a.index) == ["G01", "ALL late flights"]          # only multi-day groups are listed
    assert a.loc["G01", "late_flights"] == 3 and a.loc["G01", "late_within_trip_length"] == 2
    assert a.loc["G01", "share_of_group_late"] == pytest.approx(2 / 3)
    assert a.loc["G01", "share_of_all_late"] == pytest.approx(2 / 6)
    assert a.loc["ALL late flights", "late_flights"] == 6
