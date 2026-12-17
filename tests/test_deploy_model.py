"""The committed model (deploy/performance.joblib) loads and predicts.

CI runs this on Python 3.10 and 3.14, so it is the check that the hosted app
(Python 3.14) can use the saved model without retraining (audit A4)."""

from pathlib import Path

import numpy as np
import pytest

from src.machine_learning import models

DEPLOY_MODEL = Path(__file__).resolve().parents[1] / "deploy" / "performance.joblib"


@pytest.fixture(scope="module")
def bundle():
    if not DEPLOY_MODEL.is_file():
        pytest.skip("no deploy model in this checkout")
    b = models.load(DEPLOY_MODEL)
    assert b is not None, "deploy model is from another MODEL_VERSION; rerun train + package"
    return b


def test_metadata(bundle):
    assert bundle.version == models.MODEL_VERSION
    assert bundle.info.get("trained_at")
    assert set(bundle.used) == {"batting_runs", "batting_strike_rate", "bowling_wickets",
                                "bowling_economy"}


def test_predicts_for_a_known_batter_and_bowler(bundle):
    batter = int(bundle.bat_history["player_id"].value_counts().index[0])
    row = models.predict_batting(bundle, batter, "IPL", 1).iloc[0]
    assert np.isfinite(row["forecast_runs"]) and row["forecast_runs"] > 0
    bowler = int(bundle.bowl_history["player_id"].value_counts().index[0])
    pred = models.predict_bowling(bundle, bowler, "IPL", 1)
    assert pred and np.isfinite(pred["forecast_economy"])
