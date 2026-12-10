"""Train, evaluate and use the performance-prediction models.

Models (scikit-learn HistGradientBoostingRegressor):
    batting:  expected runs and expected balls faced in an innings
              (-> expected strike rate), Poisson loss since both are counts
    bowling:  expected wickets (Poisson) and expected economy
              (squared error, weighted by balls bowled)

Evaluation is time-based: train on matches up to TRAIN_UNTIL, test on later
matches, and compare against simple baselines so the report shows whether
the model adds anything beyond "the player's career average".
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

from src.machine_learning import features as fx

TRAIN_UNTIL = 2022          # last season (year) used for training in evaluation
MIN_PREV_INNINGS = 5        # evaluate only players with some history
# Final prediction = (1 - FORM_WEIGHT) * model + FORM_WEIGHT * last-10 form.
# 0.5 was chosen on a validation season (train <= 2021, validate 2022), not on
# the test set: it keeps the model's per-innings accuracy while reacting to
# hot/cold streaks as fast as recent form does.
FORM_WEIGHT = 0.5
MODEL_VERSION = 5


def _model(loss: str) -> HistGradientBoostingRegressor:
    return HistGradientBoostingRegressor(
        loss=loss, learning_rate=0.05, max_iter=400, max_leaf_nodes=31,
        min_samples_leaf=80, l2_regularization=1.0, early_stopping=True,
        validation_fraction=0.15, n_iter_no_change=30, random_state=42)


@dataclass
class ModelBundle:
    """Everything needed to predict: fitted models, priors and raw history."""

    bat_runs: HistGradientBoostingRegressor
    bat_sr: HistGradientBoostingRegressor
    bowl_wkts: HistGradientBoostingRegressor
    bowl_econ: HistGradientBoostingRegressor
    bat_priors: Dict[str, float]
    bowl_priors: Dict[str, float]
    bat_history: pd.DataFrame
    bowl_history: pd.DataFrame
    bat_env: Dict[str, float] = field(default_factory=dict)
    bowl_env: Dict[str, float] = field(default_factory=dict)
    metrics: Dict[str, dict] = field(default_factory=dict)
    version: int = MODEL_VERSION


# ---------------------------------------------------------------------------
# evaluation helpers
# ---------------------------------------------------------------------------

def _season_level(test: pd.DataFrame, pred_col: str, actual_col: str,
                  weight: Optional[str] = None, min_inns: int = 5) -> dict:
    """Aggregate predictions to player-season level - the level the dashboard
    compares players at - and measure error and rank correlation there."""
    t = test.assign(_w=test[weight] if weight else 1.0)
    t = t.assign(_wp=t[pred_col] * t["_w"], _wa=t[actual_col] * t["_w"])
    g = t.groupby(["player_id", "year"])
    agg = pd.DataFrame({
        "n": g.size(),
        "pred": g["_wp"].sum() / g["_w"].sum(),
        "actual": g["_wa"].sum() / g["_w"].sum(),
    })
    agg = agg[agg["n"] >= min_inns]
    if len(agg) < 3:
        return {"player_seasons": int(len(agg))}
    return {
        "player_seasons": int(len(agg)),
        "mae": round(float(mean_absolute_error(agg["actual"], agg["pred"])), 3),
        "spearman": round(float(agg["pred"].rank().corr(agg["actual"].rank())), 3),
    }


def _metrics(test: pd.DataFrame, actual: str, preds: Dict[str, str],
             weight: Optional[str] = None) -> dict:
    w = test[weight] if weight else None
    out = {"test_innings": int(len(test))}
    for name, col in preds.items():
        out[name] = {
            "innings_mae": round(float(mean_absolute_error(test[actual], test[col],
                                                           sample_weight=w)), 3),
            "innings_rmse": round(float(mean_squared_error(test[actual], test[col],
                                                           sample_weight=w) ** 0.5), 3),
            "bias": round(float(np.average(test[col] - test[actual], weights=w)), 3),
            "season": _season_level(test, col, actual, weight),
        }
    return out


# ---------------------------------------------------------------------------
# training
# ---------------------------------------------------------------------------

def _env_scale(frame: pd.DataFrame, priors: Dict[str, float]) -> pd.Series:
    """How much higher/lower scoring the league currently is than the
    reference period. Runs and economy are modelled *relative* to this, so the
    trees never have to extrapolate to scoring levels they were not trained on."""
    return frame["env_rpb"] / priors["rpb"]


def _fit_batting(train: pd.DataFrame, priors: Dict[str, float]):
    X = train[fx.BAT_FEATURES]
    runs = _model("poisson").fit(X, train["runs"] / _env_scale(train, priors))
    faced = train[train["balls_faced"] > 0]
    sr_target = 100 * faced["runs"] / faced["balls_faced"] / _env_scale(faced, priors)
    sr = _model("squared_error").fit(faced[fx.BAT_FEATURES], sr_target,
                                     sample_weight=faced["balls_faced"])
    return runs, sr


def _fit_bowling(train: pd.DataFrame, priors: Dict[str, float]):
    X = train[fx.BOWL_FEATURES]
    wkts = _model("poisson").fit(X, train["wickets"])
    econ_target = 6 * train["runs_conceded"] / train["legal_balls"] / _env_scale(train, priors)
    econ = _model("squared_error").fit(X, econ_target, sample_weight=train["legal_balls"])
    return wkts, econ


def _blend(model_pred: np.ndarray, form: pd.Series) -> np.ndarray:
    return (1 - FORM_WEIGHT) * model_pred + FORM_WEIGHT * form.values


def _predict_runs(model, frame: pd.DataFrame, priors: Dict[str, float]) -> np.ndarray:
    raw = model.predict(frame[fx.BAT_FEATURES]) * _env_scale(frame, priors).values
    return _blend(raw, frame["form_rpi"])


def _predict_sr(model, frame: pd.DataFrame, priors: Dict[str, float]) -> np.ndarray:
    raw = model.predict(frame[fx.BAT_FEATURES]) * _env_scale(frame, priors).values
    return _blend(raw, frame["form_sr"])


def _predict_econ(model, frame: pd.DataFrame, priors: Dict[str, float]) -> np.ndarray:
    raw = model.predict(frame[fx.BOWL_FEATURES]) * _env_scale(frame, priors).values
    return _blend(raw, frame["form_econ"])


def _predict_wkts(model, frame: pd.DataFrame) -> np.ndarray:
    return _blend(model.predict(frame[fx.BOWL_FEATURES]), frame["form_wpi"])


def evaluate(bat_raw: pd.DataFrame, bowl_raw: pd.DataFrame,
             train_until: int = TRAIN_UNTIL) -> Dict[str, dict]:
    """Time-split evaluation against baselines. Priors come from training years only."""
    report: Dict[str, dict] = {}

    # ---- batting
    tr_raw = bat_raw[bat_raw["date"].str[:4].astype(int) <= train_until]
    pri = fx.batting_priors(tr_raw)
    frame = fx.batting_training_frame(bat_raw, pri)
    train = frame[frame["year"] <= train_until]
    test = frame[(frame["year"] > train_until) & (frame["log_prev_inns"] >= np.log1p(MIN_PREV_INNINGS))].copy()
    runs_m, sr_m = _fit_batting(train, pri)
    test["pred_runs"] = _predict_runs(runs_m, test, pri)
    test["pred_sr"] = _predict_sr(sr_m, test, pri)
    test["base_global"] = pri["rpi"]
    test["base_career"] = test["career_rpi"]
    test["base_form"] = test["form_rpi"]
    report["batting_runs"] = _metrics(test, "runs", {
        "model": "pred_runs", "baseline_league_avg": "base_global",
        "baseline_career_avg": "base_career", "baseline_last10": "base_form"})

    test["actual_sr"] = 100 * test["runs"] / test["balls_faced"].replace(0, np.nan)
    sr = test.dropna(subset=["actual_sr"])
    report["batting_strike_rate"] = _metrics(sr, "actual_sr", {
        "model": "pred_sr", "baseline_career_sr": "career_sr", "baseline_last10": "form_sr"},
        weight="balls_faced")

    # ---- bowling
    tr_raw = bowl_raw[bowl_raw["date"].str[:4].astype(int) <= train_until]
    pri = fx.bowling_priors(tr_raw)
    frame = fx.bowling_training_frame(bowl_raw, pri)
    train = frame[frame["year"] <= train_until]
    test = frame[(frame["year"] > train_until) & (frame["log_prev_inns"] >= np.log1p(MIN_PREV_INNINGS))].copy()
    wk_m, ec_m = _fit_bowling(train, pri)
    test["pred_wkts"] = _predict_wkts(wk_m, test)
    test["pred_econ"] = _predict_econ(ec_m, test, pri)
    test["actual_econ"] = 6 * test["runs_conceded"] / test["legal_balls"]
    test["base_career_wpi"] = test["career_wpb"] * test["career_balls_per_inn"]
    test["base_global_wpi"] = pri["wpi"]
    report["bowling_wickets"] = _metrics(test, "wickets", {
        "model": "pred_wkts", "baseline_league_avg": "base_global_wpi",
        "baseline_career_avg": "base_career_wpi", "baseline_last10": "form_wpi"})
    report["bowling_economy"] = _metrics(test, "actual_econ", {
        "model": "pred_econ", "baseline_career_econ": "career_econ",
        "baseline_last10": "form_econ"}, weight="legal_balls")
    report["split"] = {"train_until": train_until, "test_from": train_until + 1,
                       "min_previous_innings": MIN_PREV_INNINGS, "form_weight": FORM_WEIGHT}
    return report


def train_all(conn: sqlite3.Connection, evaluate_first: bool = True) -> ModelBundle:
    """Evaluate on a time split, then refit on all data for use in the dashboard."""
    bat_raw, bowl_raw = fx.load_batting(conn), fx.load_bowling(conn)
    metrics = evaluate(bat_raw, bowl_raw) if evaluate_first else {}

    bat_pri, bowl_pri = fx.batting_priors(bat_raw), fx.bowling_priors(bowl_raw)
    runs_m, sr_m = _fit_batting(fx.batting_training_frame(bat_raw, bat_pri), bat_pri)
    wk_m, ec_m = _fit_bowling(fx.bowling_training_frame(bowl_raw, bowl_pri), bowl_pri)
    return ModelBundle(runs_m, sr_m, wk_m, ec_m, bat_pri, bowl_pri, bat_raw, bowl_raw,
                       bat_env=fx.latest_environment(bat_raw, "runs", "balls_faced"),
                       bowl_env=fx.latest_environment(bowl_raw, "runs_conceded", "legal_balls"),
                       metrics=metrics)


def save(bundle: ModelBundle, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, path, compress=3)


def load(path: Path) -> Optional[ModelBundle]:
    if not path.is_file():
        return None
    bundle = joblib.load(path)
    return bundle if getattr(bundle, "version", None) == MODEL_VERSION else None


# ---------------------------------------------------------------------------
# prediction
# ---------------------------------------------------------------------------

def _last_context(history: pd.DataFrame, player_id: int) -> dict:
    h = history[history["player_id"] == player_id]
    last = h.iloc[-1]
    return {"competition": last["competition"], "year": int(last["date"][:4]) + 0}


def predict_batting(bundle: ModelBundle, player_id: int, competition: Optional[str] = None,
                    innings_number: int = 1, positions: Optional[List[int]] = None,
                    year: Optional[int] = None) -> pd.DataFrame:
    """Expected runs, balls and strike rate for the player's next innings,
    one row per candidate batting position (default: positions 1-8)."""
    hist = bundle.bat_history
    if (hist["player_id"] == player_id).sum() == 0:
        return pd.DataFrame()
    ctx = _last_context(hist, player_id)
    comp = competition or ctx["competition"]
    rows = fx.batting_next_rows(hist, bundle.bat_priors, player_id, comp, innings_number,
                                positions or fx.POSITIONS, year or ctx["year"],
                                env=bundle.bat_env.get(comp, bundle.bat_priors["rpb"]))
    out = pd.DataFrame({
        "position": rows["position"].astype(int),
        "expected_runs": _predict_runs(bundle.bat_runs, rows, bundle.bat_priors),
        "expected_sr": _predict_sr(bundle.bat_sr, rows, bundle.bat_priors),
    })
    out["expected_balls"] = 100 * out["expected_runs"] / out["expected_sr"]
    out["expected_impact"] = out["expected_runs"] * out["expected_sr"] / 100
    out["usual_position"] = rows["usual_position"].values
    out["career_rpi"] = rows["career_rpi"].values
    out["form_rpi"] = rows["form_rpi"].values
    out["innings_so_far"] = int(np.expm1(rows["log_prev_inns"].iloc[0]).round())
    return out.round(2)


def predict_bowling(bundle: ModelBundle, player_id: int, competition: Optional[str] = None,
                    innings_number: int = 1, year: Optional[int] = None) -> Optional[dict]:
    hist = bundle.bowl_history
    if (hist["player_id"] == player_id).sum() == 0:
        return None
    ctx = _last_context(hist, player_id)
    comp = competition or ctx["competition"]
    row = fx.bowling_next_row(hist, bundle.bowl_priors, player_id, comp, innings_number,
                              year or ctx["year"],
                              env=bundle.bowl_env.get(comp, bundle.bowl_priors["rpb"]))
    return {
        "expected_wickets": round(float(_predict_wkts(bundle.bowl_wkts, row)[0]), 2),
        "expected_economy": round(float(_predict_econ(bundle.bowl_econ, row,
                                                      bundle.bowl_priors)[0]), 2),
        "career_econ": round(float(row["career_econ"].iloc[0]), 2),
        "form_econ": round(float(row["form_econ"].iloc[0]), 2),
        "form_wpi": round(float(row["form_wpi"].iloc[0]), 2),
        "innings_so_far": int(np.expm1(row["log_prev_inns"].iloc[0]).round()),
        "competition": competition or ctx["competition"],
    }
