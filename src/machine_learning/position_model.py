"""ML best-batting-position model.

Idea: learn which batting *styles* succeed at which positions, across all
players, then apply that to one player's style - including positions they
have rarely or never batted at.

Training rows are (player, position) pairs with enough innings.
    target   = the player's batting impact at that position relative to the
               league's impact at that position (log ratio, shrunk toward 0
               for small samples). Impact = average x strike rate / 100.
    features = the player's style measured from innings at OTHER positions
               (so the target is never part of its own features) + position.

Evaluation holds out whole players (GroupKFold): for players with two or more
well-sampled positions, does the model pick their actual best position more
often than the obvious baseline "the position they bat at most"?
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold

POSITIONS = list(range(1, 9))
MIN_INNS_AT_POSITION = 8        # a (player, position) pair needs this many innings
MIN_STYLE_BALLS = 60            # balls elsewhere needed to describe the style
K_SHRINK = 10                   # pseudo-innings pulling small samples toward league level

STYLE_FEATURES = ["style_sr", "style_boundary_pct", "style_dot_pct", "style_six_share",
                  "style_balls_per_out", "style_balls_per_inn", "style_inns_log"]
FEATURES = STYLE_FEATURES + ["position"]


def load_batting(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql_query("""
        SELECT player_id, batting_position AS position, runs, balls_faced, is_out,
               fours, sixes, dots
        FROM batting_stats""", conn)


def _league_by_position(bat: pd.DataFrame) -> pd.DataFrame:
    g = bat.groupby("position")
    lg = pd.DataFrame({"runs": g["runs"].sum(), "balls": g["balls_faced"].sum(),
                       "outs": g["is_out"].sum(), "inns": g.size()})
    lg["avg"] = lg["runs"] / lg["outs"].clip(lower=1)
    lg["sr"] = 100 * lg["runs"] / lg["balls"].clip(lower=1)
    lg["impact"] = lg["avg"] * lg["sr"] / 100
    return lg


def _totals(df: pd.DataFrame, keys: List[str]) -> pd.DataFrame:
    g = df.groupby(keys)
    return pd.DataFrame({
        "inns": g.size(), "runs": g["runs"].sum(), "balls": g["balls_faced"].sum(),
        "outs": g["is_out"].sum(), "fours": g["fours"].sum(), "sixes": g["sixes"].sum(),
        "dots": g["dots"].sum(),
    })


def _style(t: pd.DataFrame) -> pd.DataFrame:
    """Style metrics from totals (columns as produced by _totals)."""
    balls = t["balls"].clip(lower=1)
    out = pd.DataFrame(index=t.index)
    out["style_sr"] = 100 * t["runs"] / balls
    out["style_boundary_pct"] = 100 * (t["fours"] + t["sixes"]) / balls
    out["style_dot_pct"] = 100 * t["dots"] / balls
    out["style_six_share"] = t["sixes"] / (t["fours"] + t["sixes"]).clip(lower=1)
    out["style_balls_per_out"] = t["balls"] / t["outs"].clip(lower=1)
    out["style_balls_per_inn"] = t["balls"] / t["inns"].clip(lower=1)
    out["style_inns_log"] = np.log1p(t["inns"])
    return out


def build_dataset(bat: pd.DataFrame) -> pd.DataFrame:
    """One row per (player, position) with >= MIN_INNS_AT_POSITION innings."""
    bat = bat[bat["position"].between(1, 8)]
    league = _league_by_position(bat)
    per_pos = _totals(bat, ["player_id", "position"])
    overall = _totals(bat, ["player_id"])

    rows = per_pos[per_pos["inns"] >= MIN_INNS_AT_POSITION].reset_index()
    # style from innings at other positions = overall - this position
    other = overall.loc[rows["player_id"]].reset_index(drop=True) - \
        rows[overall.columns].reset_index(drop=True)
    rows = rows[other["balls"].values >= MIN_STYLE_BALLS].reset_index(drop=True)
    other = other[other["balls"] >= MIN_STYLE_BALLS].reset_index(drop=True)
    rows = pd.concat([rows, _style(other)], axis=1)

    lg = league.loc[rows["position"]].reset_index(drop=True)
    # shrink the player's runs/outs/balls toward league level at that position
    k = K_SHRINK
    runs = rows["runs"] + k * lg["runs"] / lg["inns"]
    outs = rows["outs"] + k * lg["outs"] / lg["inns"]
    balls = rows["balls"] + k * lg["balls"] / lg["inns"]
    impact = (runs / outs) * (100 * runs / balls) / 100
    rows["rel_impact"] = impact / lg["impact"]
    rows["target"] = np.log(rows["rel_impact"])
    return rows


def _model() -> HistGradientBoostingRegressor:
    return HistGradientBoostingRegressor(learning_rate=0.05, max_iter=300, max_leaf_nodes=15,
                                         min_samples_leaf=30, l2_regularization=1.0,
                                         random_state=42)


@dataclass
class PositionModel:
    model: HistGradientBoostingRegressor
    league: pd.DataFrame
    metrics: Dict[str, float] = field(default_factory=dict)


def evaluate(data: pd.DataFrame, folds: int = 5) -> Dict[str, float]:
    oof = np.zeros(len(data))
    for tr, te in GroupKFold(n_splits=folds).split(data, groups=data["player_id"]):
        m = _model().fit(data.iloc[tr][FEATURES], data.iloc[tr]["target"],
                         sample_weight=data.iloc[tr]["inns"])
        oof[te] = m.predict(data.iloc[te][FEATURES])
    d = data.assign(pred=oof)

    multi = d.groupby("player_id").filter(lambda g: len(g) >= 2)
    hits_model = hits_usual = hits_top = 0
    chance = 0.0
    players = 0
    for _, g in multi.groupby("player_id"):
        actual = g.loc[g["target"].idxmax(), "position"]
        hits_model += g.loc[g["pred"].idxmax(), "position"] == actual
        hits_usual += g.loc[g["inns"].idxmax(), "position"] == actual
        hits_top += g["position"].min() == actual
        chance += 1 / len(g)
        players += 1
    resid = d["target"] - d["pred"]
    return {
        "pairs": int(len(d)),
        "players_with_2plus_positions": int(players),
        "top1_accuracy_model": round(hits_model / max(players, 1), 3),
        "top1_accuracy_most_used_position": round(hits_usual / max(players, 1), 3),
        "top1_accuracy_highest_position": round(hits_top / max(players, 1), 3),
        "top1_accuracy_random": round(chance / max(players, 1), 3),
        "rel_impact_rmse_log": round(float(np.sqrt(np.average(resid ** 2, weights=d["inns"]))), 3),
        "rel_impact_rmse_log_baseline_zero": round(
            float(np.sqrt(np.average(d["target"] ** 2, weights=d["inns"]))), 3),
    }


def train(bat: pd.DataFrame) -> PositionModel:
    data = build_dataset(bat)
    metrics = evaluate(data)
    model = _model().fit(data[FEATURES], data["target"], sample_weight=data["inns"])
    league = _league_by_position(bat[bat["position"].between(1, 8)])
    return PositionModel(model, league, metrics)


def predict(pm: PositionModel, bat: pd.DataFrame, player_id: int) -> Optional[pd.DataFrame]:
    """Predicted relative impact at positions 1-8 from the player's overall style."""
    hist = bat[(bat["player_id"] == player_id) & bat["position"].between(1, 8)]
    if hist["balls_faced"].sum() < MIN_STYLE_BALLS:
        return None
    style = _style(_totals(hist.assign(_k=0), ["_k"])).iloc[0]
    rows = pd.DataFrame([{**style.to_dict(), "position": p} for p in POSITIONS])
    rel = np.exp(pm.model.predict(rows[FEATURES]))
    lg = pm.league.loc[POSITIONS]
    per_pos = hist.groupby("position").size().reindex(POSITIONS, fill_value=0)
    return pd.DataFrame({
        "position": POSITIONS,
        "predicted_rel_impact": rel.round(3),
        "league_impact": lg["impact"].round(2).values,
        "predicted_impact": (rel * lg["impact"].values).round(2),
        "innings_there": per_pos.values,
    })
