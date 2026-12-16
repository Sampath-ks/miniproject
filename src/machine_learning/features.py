"""Feature engineering for per-innings performance prediction.

Leakage rule: the features for an innings are built only from that player's
innings *before* it (cumulative sums shifted by one). The same "state" columns,
unshifted, describe a player *after* their latest innings - that is what the
dashboard uses to predict the next innings.

Small samples are smoothed toward the league average (empirical-Bayes style),
so a player with two innings is not treated as averaging 80.
"""

from __future__ import annotations

import sqlite3
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

COMPETITIONS = ["IPL", "SMAT", "T20I"]
POSITIONS = list(range(1, 9))   # positions offered for "what if he batted at #n"

# smoothing strengths (pseudo-innings / pseudo-balls of league-average data)
K_INNS = 8
K_BALLS = 60
WINDOW = 10                     # recent-form window, in innings
ENV_MATCHES = 60                # scoring-environment window, in matches per competition

BAT_FEATURES = [
    "log_prev_inns", "career_rpi", "career_sr", "career_boundary_pct", "career_out_rate",
    "form_rpi", "form_sr", "usual_position", "position", "position_delta",
    "innings_number", "env_rpb", "comp_IPL", "comp_SMAT", "comp_T20I",
]
BOWL_FEATURES = [
    "log_prev_inns", "career_econ", "career_wpb", "career_balls_per_inn", "career_dot_pct",
    "form_econ", "form_wpi", "innings_number", "env_rpb", "comp_IPL", "comp_SMAT", "comp_T20I",
]


# ---------------------------------------------------------------------------
# raw innings
# ---------------------------------------------------------------------------

def load_batting(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql_query("""
        SELECT b.player_id, m.match_date AS date, m.match_id, i.innings_number,
               c.code AS competition, b.batting_position AS position,
               b.runs, b.balls_faced, b.is_out, b.fours + b.sixes AS boundaries
        FROM batting_stats b
        JOIN matches m ON m.match_id = b.match_id
        JOIN innings i ON i.innings_id = b.innings_id
        JOIN competitions c ON c.competition_id = m.competition_id
        ORDER BY b.player_id, m.match_date, m.match_id, i.innings_number""", conn)


def load_bowling(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql_query("""
        SELECT w.player_id, m.match_date AS date, m.match_id, i.innings_number,
               c.code AS competition, w.legal_balls, w.runs_conceded, w.wickets, w.dots
        FROM bowling_stats w
        JOIN matches m ON m.match_id = w.match_id
        JOIN innings i ON i.innings_id = w.innings_id
        JOIN competitions c ON c.competition_id = m.competition_id
        WHERE w.legal_balls > 0
        ORDER BY w.player_id, m.match_date, m.match_id, i.innings_number""", conn)


# ---------------------------------------------------------------------------
# cumulative "state" columns
# ---------------------------------------------------------------------------

def _state(df: pd.DataFrame, cols: List[str], shift: bool) -> pd.DataFrame:
    """Career-to-date and last-WINDOW sums of ``cols`` per player.

    shift=True  -> totals *before* each innings (training rows)
    shift=False -> totals *including* each innings (state after it)
    """
    g = df.groupby("player_id", sort=False)
    out = pd.DataFrame(index=df.index)
    out["s_inns"] = g.cumcount() + (0 if shift else 1)
    for col in cols:
        cum = g[col].cumsum()
        roll = g[col].transform(lambda s: s.rolling(WINDOW, min_periods=1).sum())
        if shift:
            cum = cum - df[col]
            # sum of the WINDOW innings before this one
            roll = g[col].transform(lambda s: s.shift(1).rolling(WINDOW, min_periods=1).sum())
        out[f"c_{col}"] = cum
        out[f"w_{col}"] = roll.fillna(0)
    out["w_inns"] = np.minimum(out["s_inns"], WINDOW)
    return out


def _comp_dummies(df: pd.DataFrame) -> pd.DataFrame:
    for comp in COMPETITIONS:
        df[f"comp_{comp}"] = (df["competition"] == comp).astype(int)
    return df


# ---------------------------------------------------------------------------
# scoring environment
# ---------------------------------------------------------------------------

def _match_totals(df: pd.DataFrame, runs: str, balls: str) -> pd.DataFrame:
    return (df.groupby(["competition", "date", "match_id"], as_index=False)[[runs, balls]].sum()
              .sort_values(["competition", "date", "match_id"]))


def environment_by_match(df: pd.DataFrame, runs: str, balls: str,
                         default: Optional[float] = None) -> pd.Series:
    """League runs per ball before each match, per competition, indexed by match_id.

    Uses the previous ENV_MATCHES matches of the same competition played on an
    *earlier date*: matches on the same day never inform each other, whatever
    their match ids. Until a competition has 10 earlier matches it falls back to
    all of its earlier matches, and for its very first date to ``default`` (pass
    a prior computed from training data only). Without a default, that first
    date falls back to the average of all rows in ``df``.
    """
    m = _match_totals(df, runs, balls).reset_index(drop=True)
    g = m.groupby("competition")
    r_win = g[runs].transform(lambda s: s.shift(1).rolling(ENV_MATCHES, min_periods=10).sum())
    b_win = g[balls].transform(lambda s: s.shift(1).rolling(ENV_MATCHES, min_periods=10).sum())
    r_all = g[runs].transform(lambda s: s.shift(1).cumsum())
    b_all = g[balls].transform(lambda s: s.shift(1).cumsum())
    env = (r_win / b_win).fillna(r_all / b_all.replace(0, np.nan))
    # every match of a day takes the value of that day's first match, which
    # only saw earlier dates
    env = env.groupby([m["competition"], m["date"]]).transform(lambda s: s.iloc[0])
    if default is None:
        default = m[runs].sum() / max(m[balls].sum(), 1)
    return pd.Series(env.fillna(default).values, index=m["match_id"].values)


def latest_environment(df: pd.DataFrame, runs: str, balls: str) -> Dict[str, float]:
    """Current scoring environment per competition (last ENV_MATCHES matches)."""
    m = _match_totals(df, runs, balls)
    out = {}
    for comp, grp in m.groupby("competition"):
        tail = grp.tail(ENV_MATCHES)
        out[comp] = float(tail[runs].sum() / max(tail[balls].sum(), 1))
    return out


def batting_priors(df: pd.DataFrame) -> Dict[str, float]:
    return {
        "rpi": df["runs"].mean(),
        "rpb": df["runs"].sum() / max(df["balls_faced"].sum(), 1),
        "bpb": df["boundaries"].sum() / max(df["balls_faced"].sum(), 1),
        "out_rate": df["is_out"].mean(),
        "position": df["position"].mean(),
    }


def bowling_priors(df: pd.DataFrame) -> Dict[str, float]:
    balls = max(df["legal_balls"].sum(), 1)
    return {
        "rpb": df["runs_conceded"].sum() / balls,
        "wpb": df["wickets"].sum() / balls,
        "wpi": df["wickets"].mean(),
        "bpi": df["legal_balls"].mean(),
        "dpb": df["dots"].sum() / balls,
    }


def _batting_features(df: pd.DataFrame, st: pd.DataFrame, pri: Dict[str, float]) -> pd.DataFrame:
    out = df.copy()
    n = st["s_inns"]
    out["log_prev_inns"] = np.log1p(n)
    out["career_rpi"] = (st["c_runs"] + K_INNS * pri["rpi"]) / (n + K_INNS)
    out["career_sr"] = 100 * (st["c_runs"] + K_BALLS * pri["rpb"]) / (st["c_balls_faced"] + K_BALLS)
    out["career_boundary_pct"] = 100 * (st["c_boundaries"] + K_BALLS * pri["bpb"]) / (
        st["c_balls_faced"] + K_BALLS)
    out["career_out_rate"] = (st["c_is_out"] + K_INNS * pri["out_rate"]) / (n + K_INNS)
    out["form_rpi"] = (st["w_runs"] + 3 * pri["rpi"]) / (st["w_inns"] + 3)
    out["form_sr"] = 100 * (st["w_runs"] + 20 * pri["rpb"]) / (st["w_balls_faced"] + 20)
    out["usual_position"] = (st["c_position"] + 2 * pri["position"]) / (n + 2)
    out["position_delta"] = out["position"] - out["usual_position"]
    out["year"] = out["date"].str[:4].astype(int)
    return _comp_dummies(out)


def _with_env(frame: pd.DataFrame, env: pd.Series) -> pd.DataFrame:
    frame["env_rpb"] = frame["match_id"].map(env).values
    return frame


def _bowling_features(df: pd.DataFrame, st: pd.DataFrame, pri: Dict[str, float]) -> pd.DataFrame:
    out = df.copy()
    n = st["s_inns"]
    balls = st["c_legal_balls"]
    out["log_prev_inns"] = np.log1p(n)
    out["career_econ"] = 6 * (st["c_runs_conceded"] + K_BALLS * pri["rpb"]) / (balls + K_BALLS)
    out["career_wpb"] = (st["c_wickets"] + K_BALLS * pri["wpb"]) / (balls + K_BALLS)
    out["career_balls_per_inn"] = (balls + K_INNS * pri["bpi"]) / (n + K_INNS)
    out["career_dot_pct"] = 100 * (st["c_dots"] + K_BALLS * pri["dpb"]) / (balls + K_BALLS)
    out["form_econ"] = 6 * (st["w_runs_conceded"] + 24 * pri["rpb"]) / (st["w_legal_balls"] + 24)
    out["form_wpi"] = (st["w_wickets"] + 3 * pri["wpi"]) / (st["w_inns"] + 3)
    out["year"] = out["date"].str[:4].astype(int)
    return _comp_dummies(out)


BAT_STATE_COLS = ["runs", "balls_faced", "is_out", "boundaries", "position"]
BOWL_STATE_COLS = ["legal_balls", "runs_conceded", "wickets", "dots"]


def batting_training_frame(df: pd.DataFrame, pri: Dict[str, float]) -> pd.DataFrame:
    frame = _batting_features(df, _state(df, BAT_STATE_COLS, shift=True), pri)
    return _with_env(frame, environment_by_match(df, "runs", "balls_faced", pri["rpb"]))


def bowling_training_frame(df: pd.DataFrame, pri: Dict[str, float]) -> pd.DataFrame:
    frame = _bowling_features(df, _state(df, BOWL_STATE_COLS, shift=True), pri)
    return _with_env(frame, environment_by_match(df, "runs_conceded", "legal_balls", pri["rpb"]))


# ---------------------------------------------------------------------------
# "next innings" rows for prediction
# ---------------------------------------------------------------------------

def _latest_state(df: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
    st = _state(df, cols, shift=False)
    last = df.groupby("player_id", sort=False).tail(1).index
    return df.loc[last], st.loc[last]


def batting_next_rows(df: pd.DataFrame, pri: Dict[str, float], player_id: int,
                      competition: str, innings_number: int,
                      positions: List[int], year: int, env: float) -> pd.DataFrame:
    """One feature row per candidate position for a player's next innings."""
    hist = df[df["player_id"] == player_id]
    if hist.empty:
        return pd.DataFrame()
    last, st = _latest_state(hist, BAT_STATE_COLS)
    rows = []
    for pos in positions:
        row = last.copy()
        row["position"], row["competition"] = pos, competition
        row["innings_number"], row["date"] = innings_number, f"{year}-01-01"
        rows.append(_batting_features(row, st, pri).assign(env_rpb=env))
    return pd.concat(rows, ignore_index=True)


def bowling_next_row(df: pd.DataFrame, pri: Dict[str, float], player_id: int,
                     competition: str, innings_number: int, year: int,
                     env: float) -> pd.DataFrame:
    hist = df[df["player_id"] == player_id]
    if hist.empty:
        return pd.DataFrame()
    last, st = _latest_state(hist, BOWL_STATE_COLS)
    row = last.copy()
    row["competition"], row["innings_number"], row["date"] = competition, innings_number, f"{year}-01-01"
    return _bowling_features(row, st, pri).assign(env_rpb=env).reset_index(drop=True)
