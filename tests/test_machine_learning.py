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
    for key in ("batting_runs", "batting_strike_rate", "bowling_wickets", "bowling_economy"):
        assert "model" in bundle.metrics[key]
        assert any(k.startswith("baseline") for k in bundle.metrics[key])
    assert bundle.metrics["split"]["form_weight"] == ml.FORM_WEIGHT


def test_predict_batting_per_position(bundle) -> None:
    pred = ml.predict_batting(bundle, player_id=1, competition="IPL")
    assert pred["position"].tolist() == fx.POSITIONS
    assert (pred["expected_runs"] > 0).all() and (pred["expected_sr"] > 0).all()
    assert ml.predict_batting(bundle, player_id=999_999).empty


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
