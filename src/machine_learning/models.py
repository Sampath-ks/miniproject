"""Train, evaluate and use the performance-prediction models.

Models (scikit-learn HistGradientBoostingRegressor):
    batting:  expected runs and expected balls faced in an innings
              (-> expected strike rate), Poisson loss since both are counts
    bowling:  expected wickets (Poisson) and expected economy
              (squared error, weighted by balls bowled)

Evaluation (src/machine_learning/evaluation.py) is rolling-origin: train on
seasons up to Y, test on season Y+1, for every Y, against simple baselines.
For each target the dashboard uses the model only if it beat raw last-10 form
in that evaluation; otherwise it shows last-10 form. Either way the forecast
carries an 80% range calibrated on an earlier season (intervals.py).
"""

from __future__ import annotations

import platform
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

from src.machine_learning import features as fx
from src.machine_learning import intervals

MIN_PREV_INNINGS = 5        # evaluate only players with some history
# Final prediction = (1 - FORM_WEIGHT) * model + FORM_WEIGHT * last-10 form.
# 0.5 was chosen on a validation season (train <= 2021, validate 2022), not on
# the test set: it keeps the model's per-innings accuracy while reacting to
# hot/cold streaks as fast as recent form does.
FORM_WEIGHT = 0.5
MODEL_VERSION = 6
# Modelling choices (features, hyperparameters, FORM_WEIGHT, the decision rule
# and the interval method) were locked on this date. Every season up to then
# was seen during development; the first season ingested after the last match
# in the training data is the first true holdout.
LOCKED_ON = "2026-12-16"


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
    # target -> "model" or "last10": what the dashboard shows (evaluation decision)
    used: Dict[str, str] = field(default_factory=dict)
    # target -> interval spec (intervals.fit), only for targets whose coverage passed
    intervals: Dict[str, dict] = field(default_factory=dict)
    # training date, data version, library versions, holdout boundary
    info: Dict[str, Any] = field(default_factory=dict)
    version: int = MODEL_VERSION


# ---------------------------------------------------------------------------
# evaluation helpers
# ---------------------------------------------------------------------------

def _season_level(test: pd.DataFrame, pred_col: str, actual_col: str,
                  weight: Optional[str] = None, min_inns: int = 5) -> dict:
    """Aggregate predictions to player-season level - the level the dashboard
    compares players at - and measure error and rank correlation there.

    Two versions:
      pre_season_*  the forecast made before the player's first innings of the
                    season, against the season's actual average. Unbiased: the
                    forecast contains nothing from the season it is scored on.
      mae/spearman  ("in-season") the average of every forecast made during the
                    season. Biased toward short form windows: late in a season,
                    a last-5 window is mostly that same season's innings. Kept
                    for reference only.
    Rows must be in date order within each player (the training frames are).
    """
    t = test.assign(_w=test[weight] if weight else 1.0)
    t = t.assign(_wp=t[pred_col] * t["_w"], _wa=t[actual_col] * t["_w"])
    g = t.groupby(["player_id", "year"])
    agg = pd.DataFrame({
        "n": g.size(),
        "pred": g["_wp"].sum() / g["_w"].sum(),
        "first": g[pred_col].first(),
        "actual": g["_wa"].sum() / g["_w"].sum(),
    })
    agg = agg[agg["n"] >= min_inns]
    if len(agg) < 3:
        return {"player_seasons": int(len(agg))}

    def rank_corr(col: str) -> float:
        # a constant column has no rank correlation: NaN, without numpy's divide warning
        if agg[col].nunique() < 2 or agg["actual"].nunique() < 2:
            return float("nan")
        return round(float(agg[col].rank().corr(agg["actual"].rank())), 3)

    return {
        "player_seasons": int(len(agg)),
        "pre_season_mae": round(float(mean_absolute_error(agg["actual"], agg["first"])), 3),
        "pre_season_spearman": rank_corr("first"),
        "mae": round(float(mean_absolute_error(agg["actual"], agg["pred"])), 3),
        "spearman": rank_corr("pred"),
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


# "_raw_*" = the trees alone; "_predict_*" = blended with smoothed last-10 form
def _raw_runs(model, frame: pd.DataFrame, priors: Dict[str, float]) -> np.ndarray:
    return model.predict(frame[fx.BAT_FEATURES]) * _env_scale(frame, priors).values


def _raw_sr(model, frame: pd.DataFrame, priors: Dict[str, float]) -> np.ndarray:
    return model.predict(frame[fx.BAT_FEATURES]) * _env_scale(frame, priors).values


def _raw_econ(model, frame: pd.DataFrame, priors: Dict[str, float]) -> np.ndarray:
    return model.predict(frame[fx.BOWL_FEATURES]) * _env_scale(frame, priors).values


def _raw_wkts(model, frame: pd.DataFrame) -> np.ndarray:
    return model.predict(frame[fx.BOWL_FEATURES])


def _predict_runs(model, frame: pd.DataFrame, priors: Dict[str, float]) -> np.ndarray:
    return _blend(_raw_runs(model, frame, priors), frame["form_rpi"])


def _predict_sr(model, frame: pd.DataFrame, priors: Dict[str, float]) -> np.ndarray:
    return _blend(_raw_sr(model, frame, priors), frame["form_sr"])


def _predict_econ(model, frame: pd.DataFrame, priors: Dict[str, float]) -> np.ndarray:
    return _blend(_raw_econ(model, frame, priors), frame["form_econ"])


def _predict_wkts(model, frame: pd.DataFrame) -> np.ndarray:
    return _blend(_raw_wkts(model, frame), frame["form_wpi"])


def _data_version(conn: Optional[sqlite3.Connection]) -> Dict[str, str]:
    if conn is None:
        return {}
    try:
        return dict(conn.execute("SELECT key, value FROM meta").fetchall())
    except sqlite3.Error:
        return {}


def _info(conn, bat_raw: pd.DataFrame) -> Dict[str, Any]:
    import sklearn

    data = _data_version(conn)
    return {
        "model_version": MODEL_VERSION,
        "trained_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_built_at": data.get("built_at", "unknown"),
        "data_downloaded_on": data.get("downloaded_on", "unknown"),
        "last_match_in_training": str(bat_raw["date"].max()),
        "choices_locked_on": LOCKED_ON,
        "python": platform.python_version(),
        "scikit_learn": sklearn.__version__,
        "numpy": np.__version__,
        "pandas": pd.__version__,
    }


def train_all(conn: Optional[sqlite3.Connection], evaluate_first: bool = True) -> ModelBundle:
    """Rolling-origin evaluation, then refit on all data for use in the dashboard."""
    from src.machine_learning import evaluation  # imports this module

    bat_raw, bowl_raw = fx.load_batting(conn), fx.load_bowling(conn)
    report = evaluation.rolling_evaluation(bat_raw, bowl_raw) if evaluate_first else {}

    bat_pri, bowl_pri = fx.batting_priors(bat_raw), fx.bowling_priors(bowl_raw)
    runs_m, sr_m = _fit_batting(fx.batting_training_frame(bat_raw, bat_pri), bat_pri)
    wk_m, ec_m = _fit_bowling(fx.bowling_training_frame(bowl_raw, bowl_pri), bowl_pri)
    targets = report.get("targets", {})
    return ModelBundle(runs_m, sr_m, wk_m, ec_m, bat_pri, bowl_pri, bat_raw, bowl_raw,
                       bat_env=fx.latest_environment(bat_raw, "runs", "balls_faced"),
                       bowl_env=fx.latest_environment(bowl_raw, "runs_conceded", "legal_balls"),
                       metrics=report,
                       used={k: v["decision"]["used"] for k, v in targets.items()},
                       intervals=report.get("final_intervals", {}),
                       info=_info(conn, bat_raw))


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

def _last10(history: pd.DataFrame, player_id: int, num: str, den: Optional[str] = None,
            scale: float = 1.0) -> float:
    """Raw last-10-innings figure: mean of ``num``, or scale * sum(num) / sum(den)."""
    h = history[history["player_id"] == player_id].tail(fx.WINDOW)
    if den is None:
        return float(h[num].mean())
    d = h[den].sum()
    return float(scale * h[num].sum() / d) if d > 0 else float("nan")


def _with_range(bundle: ModelBundle, target: str, value) -> tuple:
    spec = bundle.intervals.get(target)
    if spec is None:
        return value, None, None
    lo, hi = intervals.apply(spec, value)
    return value, lo, hi


def _choose(bundle: ModelBundle, target: str, model_value, form_value):
    return model_value if bundle.used.get(target, "model") == "model" else form_value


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
    # what the dashboard shows: the model, or raw last-10 form if the model did
    # not beat it in the rolling evaluation, with an 80% range where calibrated
    last10_runs = _last10(hist, player_id, "runs")
    last10_sr = _last10(hist, player_id, "runs", "balls_faced", 100)
    out["last10_runs"], out["last10_sr"] = last10_runs, last10_sr
    out["forecast_runs"] = _choose(bundle, "batting_runs", out["expected_runs"], last10_runs)
    out["forecast_sr"] = _choose(bundle, "batting_strike_rate", out["expected_sr"], last10_sr)
    _, lo, hi = _with_range(bundle, "batting_runs", out["forecast_runs"].values)
    out["runs_low"], out["runs_high"] = (lo, hi) if lo is not None else (np.nan, np.nan)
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
    exp_w = float(_predict_wkts(bundle.bowl_wkts, row)[0])
    exp_e = float(_predict_econ(bundle.bowl_econ, row, bundle.bowl_priors)[0])
    last10_w = _last10(hist, player_id, "wickets")
    last10_e = _last10(hist, player_id, "runs_conceded", "legal_balls", 6)
    fc_w = _choose(bundle, "bowling_wickets", exp_w, last10_w)
    fc_e = _choose(bundle, "bowling_economy", exp_e, last10_e)
    _, w_lo, w_hi = _with_range(bundle, "bowling_wickets", fc_w)
    _, e_lo, e_hi = _with_range(bundle, "bowling_economy", fc_e)

    def first(v):
        return None if v is None else round(float(np.asarray(v).ravel()[0]), 2)

    return {
        "expected_wickets": round(exp_w, 2),
        "expected_economy": round(exp_e, 2),
        "last10_wickets": round(last10_w, 2),
        "last10_economy": round(last10_e, 2),
        "forecast_wickets": round(fc_w, 2),
        "forecast_economy": round(fc_e, 2),
        "wickets_low": first(w_lo), "wickets_high": first(w_hi),
        "economy_low": first(e_lo), "economy_high": first(e_hi),
        "career_econ": round(float(row["career_econ"].iloc[0]), 2),
        "form_econ": round(float(row["form_econ"].iloc[0]), 2),
        "form_wpi": round(float(row["form_wpi"].iloc[0]), 2),
        "innings_so_far": int(np.expm1(row["log_prev_inns"].iloc[0]).round()),
        "competition": competition or ctx["competition"],
    }
