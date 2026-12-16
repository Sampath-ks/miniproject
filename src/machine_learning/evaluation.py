"""Rolling-origin evaluation of the next-innings models.

For every season Y: priors, scoring environment and models are fitted on
seasons up to Y only, then scored on season Y+1 (players with at least
MIN_PREV_INNINGS earlier innings). Each model is compared with simple baselines
on exactly the same innings.

The interval method was fixed before this evaluation was first run. The
decision rule was first fixed on the in-season season-level error; the first
run showed that metric is biased toward short form windows (see
models._season_level), and with the project owner's approval the rule was
changed to the pre-season version before any result was used (Phase 2,
2026-12-16). The same seasons were looked at while the model was developed, so
these scores are still optimistic; the first season ingested after
models.LOCKED_ON is the first untouched holdout.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance

from src.machine_learning import features as fx
from src.machine_learning import intervals
from src.machine_learning import models as ml

FIRST_TRAIN_UNTIL = 2018   # this fold only calibrates the intervals of the next one
REPORT_FROM = 2019         # reported folds: train <= 2019 ... train <= last year - 1
INTERVAL_TOLERANCE = 0.05  # ship a range only if pooled coverage is within 5 points
IMPORTANCE_ROWS = 4000
SEED = 0

DECISION_RULE = (
    "For each target, the dashboard uses the model if its pre-season error (the forecast "
    "made before a player's first innings of the season, against that season's actual "
    "average, pooled over every reported test season) is lower than raw "
    "last-10-innings form's. Otherwise it shows last-10 form and says so.")
DECISION_RULE_HISTORY = (
    "The rule first used in-season error (every forecast in a season averaged). That "
    "metric favours short form windows, because late in a season they are made of the "
    "same season's innings: raw last-5 form scored best on it but worst both per innings "
    "and pre-season. The rule was switched to pre-season error, with approval, after the "
    "first run and before any result was used.")

METHOD_LABELS = {
    "model": "ML model, blended 50/50 with form",
    "unblended": "ML model alone",
    "league": "League average",
    "career": "Career average (smoothed)",
    "last5": "Last 5 innings",
    "last10": "Last 10 innings",
    "last10s": "Last 10 innings, smoothed",
}

TARGETS = {
    "batting_runs": {"actual": "runs", "weight": None, "unit": "runs", "interval": True},
    "batting_strike_rate": {"actual": "actual_sr", "weight": "balls_faced", "unit": "SR",
                            "interval": False},
    "bowling_wickets": {"actual": "wickets", "weight": None, "unit": "wickets",
                        "interval": True},
    "bowling_economy": {"actual": "actual_econ", "weight": "legal_balls", "unit": "runs/over",
                        "interval": True},
}


def _col(target: str, method: str) -> str:
    return f"p_{method}__{target}"


# ---------------------------------------------------------------------------
# raw recent-form windows (independent of priors, computed once)
# ---------------------------------------------------------------------------

def _windows(raw: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
    """Sums over each player's previous 5 and 10 innings (this innings excluded)."""
    g = raw.groupby("player_id", sort=False)
    out = pd.DataFrame(index=raw.index)
    before = g.cumcount()
    for n in (5, 10):
        out[f"r{n}_inns"] = before.clip(upper=n)
        for c in cols:
            out[f"r{n}_{c}"] = g[c].transform(
                lambda s, n=n: s.shift(1).rolling(n, min_periods=1).sum()).fillna(0)
    return out


def _ratio(num: pd.Series, den: pd.Series, scale: float, fallback: pd.Series) -> pd.Series:
    return (scale * num / den.replace(0, np.nan)).fillna(fallback)


# ---------------------------------------------------------------------------
# one fold
# ---------------------------------------------------------------------------

def _split(frame: pd.DataFrame, train_until: int) -> Tuple[pd.DataFrame, pd.DataFrame]:
    train = frame[frame["year"] <= train_until]
    test = frame[(frame["year"] == train_until + 1)
                 & (frame["log_prev_inns"] >= np.log1p(ml.MIN_PREV_INNINGS))].copy()
    return train, test


def _batting_fold(raw: pd.DataFrame, win: pd.DataFrame, train_until: int):
    years = raw["date"].str[:4].astype(int)
    pri = fx.batting_priors(raw[years <= train_until])
    frame = fx.batting_training_frame(raw, pri).join(win)
    train, test = _split(frame, train_until)
    if train.empty or test.empty:
        return None
    runs_m, sr_m = ml._fit_batting(train, pri)
    raw_runs, raw_sr = ml._raw_runs(runs_m, test, pri), ml._raw_sr(sr_m, test, pri)

    t = "batting_runs"
    test[_col(t, "model")] = ml._blend(raw_runs, test["form_rpi"])
    test[_col(t, "unblended")] = raw_runs
    test[_col(t, "league")] = pri["rpi"]
    test[_col(t, "career")] = test["career_rpi"]
    test[_col(t, "last5")] = test["r5_runs"] / test["r5_inns"]
    test[_col(t, "last10")] = test["r10_runs"] / test["r10_inns"]
    test[_col(t, "last10s")] = test["form_rpi"]

    t = "batting_strike_rate"
    test["actual_sr"] = 100 * test["runs"] / test["balls_faced"].replace(0, np.nan)
    test[_col(t, "model")] = ml._blend(raw_sr, test["form_sr"])
    test[_col(t, "unblended")] = raw_sr
    test[_col(t, "league")] = 100 * pri["rpb"]
    test[_col(t, "career")] = test["career_sr"]
    test[_col(t, "last5")] = _ratio(test["r5_runs"], test["r5_balls_faced"], 100, test["career_sr"])
    test[_col(t, "last10")] = _ratio(test["r10_runs"], test["r10_balls_faced"], 100,
                                     test["career_sr"])
    test[_col(t, "last10s")] = test["form_sr"]
    return test, {"runs": (runs_m, train, pri), "sr": (sr_m, train, pri)}


def _bowling_fold(raw: pd.DataFrame, win: pd.DataFrame, train_until: int):
    years = raw["date"].str[:4].astype(int)
    pri = fx.bowling_priors(raw[years <= train_until])
    frame = fx.bowling_training_frame(raw, pri).join(win)
    train, test = _split(frame, train_until)
    if train.empty or test.empty:
        return None
    wk_m, ec_m = ml._fit_bowling(train, pri)
    raw_w, raw_e = ml._raw_wkts(wk_m, test), ml._raw_econ(ec_m, test, pri)

    t = "bowling_wickets"
    test[_col(t, "model")] = ml._blend(raw_w, test["form_wpi"])
    test[_col(t, "unblended")] = raw_w
    test[_col(t, "league")] = pri["wpi"]
    test[_col(t, "career")] = test["career_wpb"] * test["career_balls_per_inn"]
    test[_col(t, "last5")] = test["r5_wickets"] / test["r5_inns"]
    test[_col(t, "last10")] = test["r10_wickets"] / test["r10_inns"]
    test[_col(t, "last10s")] = test["form_wpi"]

    t = "bowling_economy"
    test["actual_econ"] = 6 * test["runs_conceded"] / test["legal_balls"]
    test[_col(t, "model")] = ml._blend(raw_e, test["form_econ"])
    test[_col(t, "unblended")] = raw_e
    test[_col(t, "league")] = 6 * pri["rpb"]
    test[_col(t, "career")] = test["career_econ"]
    test[_col(t, "last5")] = _ratio(test["r5_runs_conceded"], test["r5_legal_balls"], 6,
                                    test["career_econ"])
    test[_col(t, "last10")] = _ratio(test["r10_runs_conceded"], test["r10_legal_balls"], 6,
                                     test["career_econ"])
    test[_col(t, "last10s")] = test["form_econ"]
    return test, {"wkts": (wk_m, train, pri), "econ": (ec_m, train, pri)}


# ---------------------------------------------------------------------------
# metrics
# ---------------------------------------------------------------------------

def _score(test: pd.DataFrame, target: str) -> Dict[str, dict]:
    spec = TARGETS[target]
    data = test.dropna(subset=[spec["actual"]])
    cols = {m: _col(target, m) for m in METHOD_LABELS}
    out = ml._metrics(data, spec["actual"], cols, spec["weight"])
    n = out.pop("test_innings")
    for m in cols:
        out[m]["n"] = n
    return out


def _interval_block(tests: List[Tuple[int, pd.DataFrame]], target: str) -> dict:
    """Calibrate on fold k-1's test season, score on fold k's, for the two
    candidate methods. Returns per-season and pooled coverage and width."""
    actual = TARGETS[target]["actual"]
    block = {}
    for method in ("model", "last10"):
        col = _col(target, method)
        rows = []
        for (_, prev), (year, cur) in zip(tests, tests[1:]):
            if year < REPORT_FROM + 1:
                continue
            spec = intervals.fit(prev[col], prev[actual])
            s = intervals.score(spec, cur[col], cur[actual])
            rows.append({"test_year": year, **{k: round(v, 3) for k, v in s.items()}})
        if not rows:
            continue
        n = sum(r["n"] for r in rows)
        block[method] = {
            "by_season": rows,
            "n": n,
            "coverage": round(sum(r["coverage"] * r["n"] for r in rows) / n, 3),
            "mean_width": round(sum(r["mean_width"] * r["n"] for r in rows) / n, 3),
        }
    return block


def _importance(model, frame: pd.DataFrame, features: List[str], y: pd.Series,
                weight: Optional[pd.Series] = None) -> List[dict]:
    """Permutation importance on held-out rows: how much the error (MAE) grows
    when one feature is shuffled. Describes what the model uses, not causes."""
    rng = np.random.default_rng(SEED)
    idx = np.arange(len(frame))
    if len(idx) > IMPORTANCE_ROWS:
        idx = np.sort(rng.choice(idx, IMPORTANCE_ROWS, replace=False))
    X = frame[features].iloc[idx]
    yy = y.iloc[idx]
    w = None if weight is None else weight.iloc[idx]
    res = permutation_importance(model, X, yy, scoring="neg_mean_absolute_error", n_repeats=5,
                                 random_state=SEED, sample_weight=w)
    rows = [{"feature": f, "importance": round(float(m), 4), "std": round(float(s), 4)}
            for f, m, s in zip(features, res.importances_mean, res.importances_std)]
    return sorted(rows, key=lambda r: -r["importance"])


def _importances(bat_test, bat_models, bowl_test, bowl_models) -> Dict[str, List[dict]]:
    out = {}
    if bat_test is not None:
        m, _, pri = bat_models["runs"]
        out["batting_runs"] = _importance(m, bat_test, fx.BAT_FEATURES,
                                          bat_test["runs"] / ml._env_scale(bat_test, pri))
        faced = bat_test[bat_test["balls_faced"] > 0]
        m, _, pri = bat_models["sr"]
        out["batting_strike_rate"] = _importance(
            m, faced, fx.BAT_FEATURES,
            100 * faced["runs"] / faced["balls_faced"] / ml._env_scale(faced, pri),
            faced["balls_faced"])
    if bowl_test is not None:
        m, _, _ = bowl_models["wkts"]
        out["bowling_wickets"] = _importance(m, bowl_test, fx.BOWL_FEATURES, bowl_test["wickets"])
        m, _, pri = bowl_models["econ"]
        out["bowling_economy"] = _importance(
            m, bowl_test, fx.BOWL_FEATURES,
            6 * bowl_test["runs_conceded"] / bowl_test["legal_balls"]
            / ml._env_scale(bowl_test, pri), bowl_test["legal_balls"])
    return out


# ---------------------------------------------------------------------------
# entry point
# ---------------------------------------------------------------------------

def _target_block(target: str, tests: List[Tuple[int, pd.DataFrame]]):
    """Scores, decision and intervals for one target. Returns (block, final
    interval spec or None); block is None when no fold was reported."""
    reported = [(yr, t) for yr, t in tests if yr >= REPORT_FROM + 1]
    if not reported:
        return None, None
    by_season = []
    for yr, t in reported:
        for method, v in _score(t, target).items():
            by_season.append({"test_year": yr, "method": method, "n": v["n"],
                              "innings_mae": v["innings_mae"],
                              "innings_rmse": v["innings_rmse"], "bias": v["bias"],
                              "pre_season_mae": v["season"].get("pre_season_mae"),
                              "pre_season_spearman": v["season"].get("pre_season_spearman"),
                              "in_season_mae": v["season"].get("mae"),
                              "in_season_spearman": v["season"].get("spearman"),
                              "player_seasons": v["season"].get("player_seasons")})
    pooled = _score(pd.concat([t for _, t in reported]), target)
    block = {"unit": TARGETS[target]["unit"], "test_seasons": [yr for yr, _ in reported],
             "pooled": pooled, "by_season": by_season, "decision": _decide(pooled)}
    final_spec = None
    if TARGETS[target]["interval"]:
        used = block["decision"]["used"]
        iv = _interval_block(tests, target)
        cov = iv.get(used, {}).get("coverage")
        iv["shipped"] = bool(cov is not None
                             and abs(cov - intervals.LEVEL) <= INTERVAL_TOLERANCE)
        block["intervals"] = iv
        if iv["shipped"]:   # final range: calibrated on the most recent test season
            last = tests[-1][1]
            final_spec = intervals.fit(last[_col(target, used)], last[TARGETS[target]["actual"]])
    return block, final_spec


def _decide(pooled: Dict[str, dict]) -> dict:
    """Apply DECISION_RULE to pooled scores."""
    m_err = pooled["model"]["season"].get("pre_season_mae")
    f_err = pooled["last10"]["season"].get("pre_season_mae")
    metric = "pre_season_mae"
    if m_err is None or f_err is None:   # too few player-seasons (tiny data only)
        metric = "innings_mae"
        m_err, f_err = pooled["model"]["innings_mae"], pooled["last10"]["innings_mae"]
    return {"used": "model" if m_err < f_err else "last10", "metric": metric,
            "model_error": m_err, "last10_error": f_err}


def rolling_evaluation(bat_raw: pd.DataFrame, bowl_raw: pd.DataFrame) -> dict:
    last_year = int(bat_raw["date"].str[:4].astype(int).max())
    bat_win = _windows(bat_raw, ["runs", "balls_faced"])
    bowl_win = _windows(bowl_raw, ["wickets", "runs_conceded", "legal_balls"])

    bat_tests, bowl_tests = [], []
    bat_last = bowl_last = None
    for y in range(FIRST_TRAIN_UNTIL, last_year):
        b = _batting_fold(bat_raw, bat_win, y)
        if b is not None:
            bat_tests.append((y + 1, b[0]))
            bat_last = b
        w = _bowling_fold(bowl_raw, bowl_win, y)
        if w is not None:
            bowl_tests.append((y + 1, w[0]))
            bowl_last = w

    report: dict = {"targets": {}, "final_intervals": {}}
    for target in TARGETS:
        tests = bat_tests if target.startswith("batting") else bowl_tests
        block, final_spec = _target_block(target, tests)
        if block is None:
            continue
        report["targets"][target] = block
        if final_spec is not None:
            report["final_intervals"][target] = final_spec

    imp = _importances(bat_last[0] if bat_last else None, bat_last[1] if bat_last else None,
                       bowl_last[0] if bowl_last else None, bowl_last[1] if bowl_last else None)
    for target, rows in imp.items():
        if target in report["targets"]:
            report["targets"][target]["importance"] = rows

    report["protocol"] = {
        "scheme": "rolling origin: train on seasons <= Y, test on season Y+1",
        "test_seasons": sorted({yr for yr, _ in bat_tests if yr >= REPORT_FROM + 1}),
        "min_previous_innings": ml.MIN_PREV_INNINGS,
        "form_weight": ml.FORM_WEIGHT,
        "decision_rule": DECISION_RULE,
        "decision_rule_history": DECISION_RULE_HISTORY,
        "interval_level": intervals.LEVEL,
        "interval_tolerance": INTERVAL_TOLERANCE,
        "interval_method": ("chronological calibration: ranges learned from the previous "
                            "season's forecasts, binned by predicted value, scored on the "
                            "next season"),
        "importance_season": bat_tests[-1][0] if bat_tests else None,
        "choices_locked_on": ml.LOCKED_ON,
        "method_labels": METHOD_LABELS,
    }
    return report
