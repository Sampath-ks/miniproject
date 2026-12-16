"""Tests for ML features (no leakage), training/prediction plumbing and the position model."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.machine_learning import features as fx
from src.machine_learning import models as ml
from src.machine_learning import position_model as pm


def synthetic_batting(players: int = 40, innings: int = 30, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows, match = [], 0
    for p in range(1, players + 1):
        skill = rng.uniform(10, 35)
        usual = int(rng.integers(1, 8))
        for i in range(innings):
            match += 1
            year = 2017 + i * 8 // innings          # spreads innings over 2017-2024
            balls = int(rng.integers(1, 50))
            runs = int(rng.poisson(skill * balls / 25))
            rows.append({
                "player_id": p, "date": f"{year}-04-{1 + i % 28:02d}", "match_id": match,
                "innings_number": 1 + i % 2, "competition": ["IPL", "SMAT", "T20I"][i % 3],
                "position": int(np.clip(usual + rng.integers(-1, 2), 1, 11)),
                "runs": runs, "balls_faced": balls, "is_out": int(rng.random() < 0.7),
                "boundaries": runs // 6,
            })
    df = pd.DataFrame(rows).sort_values(["player_id", "date", "match_id"])
    return df.reset_index(drop=True)


def synthetic_bowling(players: int = 30, innings: int = 30, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows, match = [], 10_000
    for p in range(100, 100 + players):
        for i in range(innings):
            match += 1
            balls = int(rng.integers(6, 25))
            rows.append({
                "player_id": p, "date": f"{2017 + i * 8 // innings}-05-{1 + i % 28:02d}",
                "match_id": match, "innings_number": 1 + i % 2,
                "competition": ["IPL", "SMAT", "T20I"][i % 3], "legal_balls": balls,
                "runs_conceded": int(rng.poisson(balls * 1.3)),
                "wickets": int(rng.poisson(0.9)), "dots": int(balls * 0.35),
            })
    return pd.DataFrame(rows).sort_values(["player_id", "date", "match_id"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# leakage
# ---------------------------------------------------------------------------

def test_features_use_only_past_innings() -> None:
    bat = synthetic_batting(players=3, innings=15)
    pri = fx.batting_priors(bat)
    before = fx.batting_training_frame(bat, pri)

    # change the LAST innings of player 1 drastically
    changed = bat.copy()
    last = changed.index[changed["player_id"] == 1][-1]
    changed.loc[last, ["runs", "balls_faced", "boundaries"]] = [150, 60, 20]
    after = fx.batting_training_frame(changed, pri)

    cols = ["career_rpi", "career_sr", "form_rpi", "form_sr", "usual_position"]
    p1 = bat["player_id"] == 1
    # every player-1 row's features (including the changed row itself) are unchanged
    pd.testing.assert_frame_equal(before.loc[p1, cols], after.loc[p1, cols])


def test_first_innings_has_no_history() -> None:
    bat = synthetic_batting(players=2, innings=5)
    frame = fx.batting_training_frame(bat, fx.batting_priors(bat))
    first = frame.groupby("player_id").head(1)
    assert (first["log_prev_inns"] == 0).all()


def test_environment_ignores_same_day_matches() -> None:
    # two matches on the same day: neither may see the other, whatever its id
    rows = []
    for d in range(12):
        rows.append({"competition": "IPL", "date": f"2020-04-{d + 1:02d}", "match_id": d,
                     "runs": 150, "balls_faced": 120})
    rows.append({"competition": "IPL", "date": "2020-04-13", "match_id": 100,
                 "runs": 400, "balls_faced": 120})
    rows.append({"competition": "IPL", "date": "2020-04-13", "match_id": 101,
                 "runs": 150, "balls_faced": 120})
    env = fx.environment_by_match(pd.DataFrame(rows), "runs", "balls_faced", default=1.0)
    assert env.loc[101] == pytest.approx(150 / 120)
    assert env.loc[100] == env.loc[101]


def test_environment_first_date_uses_given_prior() -> None:
    rows = [{"competition": "SMAT", "date": "2021-01-01", "match_id": i, "runs": 300,
             "balls_faced": 100} for i in range(3)]
    env = fx.environment_by_match(pd.DataFrame(rows), "runs", "balls_faced", default=1.2)
    # no earlier date exists, so the prior is used rather than these matches' own runs
    assert (env == 1.2).all()


def test_environment_uses_only_earlier_matches() -> None:
    bat = synthetic_batting(players=5, innings=20)
    env = fx.environment_by_match(bat, "runs", "balls_faced")
    changed = bat.copy()
    last_match = changed["match_id"].max()
    changed.loc[changed["match_id"] == last_match, "runs"] = 500
    env2 = fx.environment_by_match(changed, "runs", "balls_faced")
    assert env.loc[last_match] == env2.loc[last_match]


# ---------------------------------------------------------------------------
# training / prediction plumbing
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def bundle():
    bat, bowl = synthetic_batting(), synthetic_bowling()
    original = (fx.load_batting, fx.load_bowling)
    fx.load_batting, fx.load_bowling = (lambda conn: bat), (lambda conn: bowl)
    try:
        yield ml.train_all(conn=None)
    finally:
        fx.load_batting, fx.load_bowling = original


def test_evaluation_report_has_baselines(bundle) -> None:
    targets = bundle.metrics["targets"]
    for key in ("batting_runs", "batting_strike_rate", "bowling_wickets", "bowling_economy"):
        pooled = targets[key]["pooled"]
        for method in ("model", "unblended", "league", "career", "last5", "last10", "last10s"):
            assert method in pooled and pooled[method]["n"] > 0
        assert targets[key]["decision"]["used"] in ("model", "last10")
        assert bundle.used[key] == targets[key]["decision"]["used"]
        # one row per method per reported test season
        seasons = targets[key]["test_seasons"]
        assert len(targets[key]["by_season"]) == len(seasons) * 7
    assert bundle.metrics["protocol"]["form_weight"] == ml.FORM_WEIGHT


def test_rolling_folds_train_only_on_earlier_seasons() -> None:
    from src.machine_learning import evaluation as ev
    bat = synthetic_batting()
    win = ev._windows(bat, ["runs", "balls_faced"])
    test, models_ = ev._batting_fold(bat, win, 2020)
    _, train, _ = models_["runs"]
    assert train["year"].max() <= 2020 and set(test["year"]) == {2021}
    # changing a later season does not change this fold's predictions
    changed = bat.copy()
    changed.loc[changed["date"].str[:4].astype(int) >= 2022, "runs"] = 300
    win2 = ev._windows(changed, ["runs", "balls_faced"])
    test2, _ = ev._batting_fold(changed, win2, 2020)
    col = ev._col("batting_runs", "model")
    assert np.allclose(test[col].values, test2[col].values)


def test_raw_last10_window_excludes_current_innings() -> None:
    from src.machine_learning import evaluation as ev
    df = pd.DataFrame({"player_id": [1] * 12, "runs": list(range(12))})
    win = ev._windows(df, ["runs"])
    # innings 11 (0-based) sees innings 1..10
    assert win.loc[11, "r10_runs"] == sum(range(1, 11)) and win.loc[11, "r10_inns"] == 10
    assert win.loc[0, "r10_runs"] == 0 and win.loc[0, "r10_inns"] == 0


def test_bundle_metadata(bundle) -> None:
    for key in ("trained_at", "data_built_at", "last_match_in_training", "choices_locked_on",
                "python", "scikit_learn", "numpy", "pandas"):
        assert key in bundle.info
    assert bundle.info["model_version"] == ml.MODEL_VERSION


def test_predict_batting_per_position(bundle) -> None:
    pred = ml.predict_batting(bundle, player_id=1, competition="IPL")
    assert pred["position"].tolist() == fx.POSITIONS
    assert (pred["expected_runs"] > 0).all() and (pred["expected_sr"] > 0).all()
    assert ml.predict_batting(bundle, player_id=999_999).empty


def test_forecast_follows_decision(bundle) -> None:
    import copy
    b = copy.copy(bundle)
    b.used = {"batting_runs": "last10", "batting_strike_rate": "model",
              "bowling_wickets": "model", "bowling_economy": "last10"}
    row = ml.predict_batting(b, player_id=1, competition="IPL", positions=[3]).iloc[0]
    last10 = bundle.bat_history[bundle.bat_history["player_id"] == 1].tail(10)["runs"].mean()
    assert row["forecast_runs"] == pytest.approx(round(last10, 2))
    assert row["forecast_sr"] == row["expected_sr"]
    bowl = ml.predict_bowling(b, player_id=100, competition="IPL")
    assert bowl["forecast_wickets"] == bowl["expected_wickets"]
    assert bowl["forecast_economy"] == bowl["last10_economy"]


def test_forecast_range_only_when_calibrated(bundle) -> None:
    import copy
    from src.machine_learning import intervals
    b = copy.copy(bundle)
    b.intervals = {}
    row = ml.predict_batting(b, player_id=1, positions=[3]).iloc[0]
    assert np.isnan(row["runs_low"]) and np.isnan(row["runs_high"])
    b.intervals = {"batting_runs": intervals.fit(np.arange(100) % 40, np.arange(100) % 50)}
    row = ml.predict_batting(b, player_id=1, positions=[3]).iloc[0]
    lo, hi = intervals.apply(b.intervals["batting_runs"], row["forecast_runs"])
    assert row["runs_low"] == pytest.approx(lo[0]) and row["runs_high"] == pytest.approx(hi[0])
    assert row["runs_low"] <= row["runs_high"]


def test_predict_bowling(bundle) -> None:
    pred = ml.predict_bowling(bundle, player_id=100, competition="T20I", innings_number=2)
    assert pred["expected_wickets"] >= 0 and 0 < pred["expected_economy"] < 30
    assert ml.predict_bowling(bundle, player_id=999_999) is None


def test_save_and_load_roundtrip(bundle, tmp_path) -> None:
    path = tmp_path / "m.joblib"
    ml.save(bundle, path)
    loaded = ml.load(path)
    assert loaded is not None and loaded.version == ml.MODEL_VERSION
    assert ml.load(tmp_path / "missing.joblib") is None


# ---------------------------------------------------------------------------
# position model
# ---------------------------------------------------------------------------

def test_position_style_excludes_target_position() -> None:
    rows = []
    for _ in range(10):
        rows.append({"player_id": 1, "position": 1, "runs": 10, "balls_faced": 10,
                     "is_out": 1, "fours": 1, "sixes": 0, "dots": 3})
        rows.append({"player_id": 1, "position": 5, "runs": 40, "balls_faced": 20,
                     "is_out": 1, "fours": 2, "sixes": 2, "dots": 5})
    data = pm.build_dataset(pd.DataFrame(rows))
    at1 = data[data["position"] == 1].iloc[0]
    at5 = data[data["position"] == 5].iloc[0]
    # the row for position 1 is described by the position-5 innings and vice versa
    assert at1["style_sr"] == pytest.approx(200.0)
    assert at5["style_sr"] == pytest.approx(100.0)


# ---------------------------------------------------------------------------
# prediction intervals
# ---------------------------------------------------------------------------

def test_interval_covers_level_on_calibration_data() -> None:
    from src.machine_learning import intervals
    rng = np.random.default_rng(3)
    pred = rng.uniform(5, 40, 5000)
    actual = rng.poisson(pred)
    spec = intervals.fit(pred, actual)
    s = intervals.score(spec, pred, actual)
    assert s["coverage"] >= intervals.LEVEL
    # and roughly holds on fresh data from the same process
    pred2 = rng.uniform(5, 40, 5000)
    s2 = intervals.score(spec, pred2, rng.poisson(pred2))
    assert abs(s2["coverage"] - intervals.LEVEL) < 0.06


def test_interval_handles_discrete_targets() -> None:
    from src.machine_learning import intervals
    rng = np.random.default_rng(4)
    pred = rng.uniform(0.2, 1.5, 4000)
    actual = rng.poisson(pred)                 # wickets: mostly 0 and 1
    spec = intervals.fit(pred, actual)
    lo, hi = intervals.apply(spec, pred)
    assert (lo <= hi).all() and (lo >= 0).all()
    assert intervals.score(spec, pred, actual)["coverage"] >= intervals.LEVEL


# ---------------------------------------------------------------------------
# saved artifact
# ---------------------------------------------------------------------------

def test_deployed_model_artifact_is_compatible() -> None:
    """The model shipped in deploy/ loads with the installed libraries, is the
    current model version and carries its metadata."""
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / "deploy" / "performance.joblib"
    if not path.is_file():
        pytest.skip("no deployed model")
    loaded = ml.load(path)
    assert loaded is not None, "deploy/performance.joblib is stale: run package_for_deploy.py"
    assert loaded.info.get("model_version") == ml.MODEL_VERSION
    assert set(loaded.used) == {"batting_runs", "batting_strike_rate", "bowling_wickets",
                                "bowling_economy"}


def test_pre_season_metric_uses_first_forecast_of_season() -> None:
    # 3 players x 6 innings in one season; the first forecast is exact, later ones are not
    rows = []
    for p, avg in ((1, 10.0), (2, 20.0), (3, 30.0)):
        for i in range(6):
            rows.append({"player_id": p, "year": 2024, "runs": avg,
                         "pred": avg if i == 0 else avg + 5})
    s = ml._season_level(pd.DataFrame(rows), "pred", "runs")
    assert s["pre_season_mae"] == pytest.approx(0.0)
    assert s["mae"] == pytest.approx(5 * 5 / 6, abs=1e-3)
    assert s["player_seasons"] == 3
