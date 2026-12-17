"""Derive innings, batting, bowling and overall player statistics from deliveries.

Input is the ``deliveries`` table as a DataFrame (ids already resolved) plus
``innings_id -> (match_id, batting_team_id, bowling_team_id, is_super_over)``.
Everything is computed from underlying totals, never by averaging averages.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.cricket_rules import rules


def concat_frames(frames: list) -> pd.DataFrame:
    """``pd.concat`` without the deprecated all-NA rule: each frame's entirely
    missing columns are dropped before joining (the join fills them back with
    missing values) and the original column order is restored. Result dtypes
    then come only from columns that hold values, as before."""
    if not frames:
        return pd.DataFrame()
    order = list(dict.fromkeys(c for f in frames for c in f.columns))
    trimmed = [f.loc[:, f.notna().any()] if len(f) else f for f in frames]
    return pd.concat(trimmed, ignore_index=True).reindex(columns=order)


def _ratio(num: pd.Series, den: pd.Series, scale: float = 1.0) -> pd.Series:
    """num / den * scale, rounded to 2 dp; NULL when den is 0."""
    out = num.astype(float) / den.replace(0, np.nan).astype(float) * scale
    return out.round(2)


def innings_totals(d: pd.DataFrame) -> pd.DataFrame:
    """Per-innings runs, wickets, legal balls and extras (super overs included)."""
    w = d.assign(
        _runs=rules.total_runs(d),
        _out1=d["wicket_type"].notna() & ~d["wicket_type"].isin(rules.NOT_OUT_KINDS),
        _out2=d["other_wicket_type"].notna() & ~d["other_wicket_type"].isin(rules.NOT_OUT_KINDS),
    )
    g = w.groupby("innings_id")
    return pd.DataFrame({
        "total_runs": g["_runs"].sum(),
        "wickets": g["_out1"].sum() + g["_out2"].sum(),
        "legal_balls": g["is_legal"].sum(),
        "extras": g["extras"].sum(),
    }).reset_index()


def _dismissals(d: pd.DataFrame) -> pd.DataFrame:
    """One row per batter dismissal: innings_id, player_id, type, credited bowler."""
    primary = d.loc[d["player_dismissed_id"].notna(),
                    ["innings_id", "player_dismissed_id", "wicket_type", "bowler_id"]]
    primary = primary.rename(columns={"player_dismissed_id": "player_id",
                                      "wicket_type": "dismissal_type"})
    other = d.loc[d["other_player_dismissed_id"].notna(),
                  ["innings_id", "other_player_dismissed_id", "other_wicket_type"]]
    other = other.rename(columns={"other_player_dismissed_id": "player_id",
                                  "other_wicket_type": "dismissal_type"})
    other["bowler_id"] = pd.NA
    parts = [p for p in (primary, other) if not p.empty]
    out = concat_frames(parts) if parts else primary.assign(bowler_id=None)
    out["is_out"] = (~out["dismissal_type"].isin(rules.NOT_OUT_KINDS)).astype(int)
    credited = out["dismissal_type"].isin(rules.BOWLER_WICKETS)
    out["dismissed_by_id"] = out["bowler_id"].where(credited)
    # a batter is dismissed at most once per innings; keep the last record
    # (e.g. retired hurt, then came back and was out)
    out = out.drop_duplicates(["innings_id", "player_id"], keep="last")
    return out[["innings_id", "player_id", "is_out", "dismissal_type", "dismissed_by_id"]]


def batting_positions(d: pd.DataFrame) -> pd.DataFrame:
    """Order in which batters arrived: first appearance as striker or non-striker."""
    s = d[["innings_id", "seq", "striker_id"]].rename(columns={"striker_id": "player_id"})
    s["role"] = 0
    n = d[["innings_id", "seq", "non_striker_id"]].rename(columns={"non_striker_id": "player_id"})
    n["role"] = 1
    both = pd.concat([s, n]).dropna(subset=["player_id"])
    both = both.sort_values(["innings_id", "seq", "role"])
    first = both.drop_duplicates(["innings_id", "player_id"], keep="first").copy()
    first["batting_position"] = first.groupby("innings_id").cumcount() + 1
    return first[["innings_id", "player_id", "batting_position"]]


def batting_stats(d: pd.DataFrame, innings_meta: pd.DataFrame) -> pd.DataFrame:
    """One row per batter per (non-super-over) innings."""
    faced = rules.faced_by_batter(d)
    w = d.assign(
        _faced=faced.astype(int),
        _four=(d["runs_off_bat"] == 4).astype(int),
        _six=(d["runs_off_bat"] == 6).astype(int),
        _dot=(faced & (d["runs_off_bat"] == 0)).astype(int),
    )
    g = w.groupby(["innings_id", "striker_id"])
    agg = pd.DataFrame({
        "runs": g["runs_off_bat"].sum(),
        "balls_faced": g["_faced"].sum(),
        "fours": g["_four"].sum(),
        "sixes": g["_six"].sum(),
        "dots": g["_dot"].sum(),
    }).reset_index().rename(columns={"striker_id": "player_id"})

    out = batting_positions(d).merge(agg, on=["innings_id", "player_id"], how="left")
    for col in ("runs", "balls_faced", "fours", "sixes", "dots"):
        out[col] = out[col].fillna(0).astype(int)

    out = out.merge(_dismissals(d), on=["innings_id", "player_id"], how="left")
    out["is_out"] = out["is_out"].fillna(0).astype(int)
    out["strike_rate"] = _ratio(out["runs"], out["balls_faced"], 100)

    meta = innings_meta[["innings_id", "match_id", "batting_team_id", "is_super_over"]]
    out = out.merge(meta, on="innings_id").rename(columns={"batting_team_id": "team_id"})
    out = out[out["is_super_over"] == 0]
    return out[["innings_id", "player_id", "match_id", "team_id", "batting_position",
                "runs", "balls_faced", "fours", "sixes", "dots", "is_out",
                "dismissal_type", "dismissed_by_id", "strike_rate"]].reset_index(drop=True)


def bowling_stats(d: pd.DataFrame, innings_meta: pd.DataFrame) -> pd.DataFrame:
    """One row per bowler per (non-super-over) innings."""
    conceded = rules.bowler_runs(d)
    w = d.assign(
        _conc=conceded,
        _wkt=rules.is_bowler_wicket(d["wicket_type"]).astype(int),
        _dot=((d["is_legal"] == 1) & (conceded == 0)).astype(int),
        _four=(d["runs_off_bat"] == 4).astype(int),
        _six=(d["runs_off_bat"] == 6).astype(int),
        _wd=(d["wides"] > 0).astype(int),
        _nb=(d["noballs"] > 0).astype(int),
    )
    g = w.groupby(["innings_id", "bowler_id"])
    out = pd.DataFrame({
        "legal_balls": g["is_legal"].sum(),
        "runs_conceded": g["_conc"].sum(),
        "wickets": g["_wkt"].sum(),
        "dots": g["_dot"].sum(),
        "fours_conceded": g["_four"].sum(),
        "sixes_conceded": g["_six"].sum(),
        "wides": g["_wd"].sum(),
        "noballs": g["_nb"].sum(),
    }).reset_index().rename(columns={"bowler_id": "player_id"})

    # maiden: one bowler bowls all 6 legal balls of an over and concedes nothing
    overs = w.groupby(["innings_id", "over_number", "bowler_id"]).agg(
        legal=("is_legal", "sum"), conc=("_conc", "sum")).reset_index()
    maidens = (overs[(overs["legal"] >= 6) & (overs["conc"] == 0)]
               .groupby(["innings_id", "bowler_id"]).size().rename("maidens").reset_index()
               .rename(columns={"bowler_id": "player_id"}))
    out = out.merge(maidens, on=["innings_id", "player_id"], how="left")
    out["maidens"] = out["maidens"].fillna(0).astype(int)
    out["economy"] = _ratio(out["runs_conceded"], out["legal_balls"], 6)

    meta = innings_meta[["innings_id", "match_id", "bowling_team_id", "is_super_over"]]
    out = out.merge(meta, on="innings_id").rename(columns={"bowling_team_id": "team_id"})
    out = out[out["is_super_over"] == 0]
    return out[["innings_id", "player_id", "match_id", "team_id", "legal_balls",
                "runs_conceded", "wickets", "maidens", "dots", "fours_conceded",
                "sixes_conceded", "wides", "noballs", "economy"]].reset_index(drop=True)


def player_performance(match_players: pd.DataFrame, bat: pd.DataFrame,
                       bowl: pd.DataFrame) -> pd.DataFrame:
    """One aggregate row per player across every imported competition."""
    perf = match_players.groupby("player_id")["match_id"].nunique().rename("matches").to_frame()

    gb = bat.groupby("player_id")
    perf = perf.join(pd.DataFrame({
        "bat_innings": gb.size(),
        "runs": gb["runs"].sum(),
        "balls_faced": gb["balls_faced"].sum(),
        "not_outs": gb["is_out"].apply(lambda s: int((s == 0).sum())),
        "_dismissals": gb["is_out"].sum(),
        "highest_score": gb["runs"].max(),
        "fifties": gb["runs"].apply(lambda s: int(((s >= 50) & (s < 100)).sum())),
        "hundreds": gb["runs"].apply(lambda s: int((s >= 100).sum())),
        "fours": gb["fours"].sum(),
        "sixes": gb["sixes"].sum(),
    }), how="left")

    best = (bowl.sort_values(["wickets", "runs_conceded"], ascending=[False, True])
            .drop_duplicates("player_id").set_index("player_id"))
    gw = bowl.groupby("player_id")
    perf = perf.join(pd.DataFrame({
        "bowl_innings": gw.size(),
        "legal_balls_bowled": gw["legal_balls"].sum(),
        "runs_conceded": gw["runs_conceded"].sum(),
        "wickets": gw["wickets"].sum(),
        "maidens": gw["maidens"].sum(),
        "best_bowling": best["wickets"].astype(str) + "/" + best["runs_conceded"].astype(str),
    }), how="left")

    counts = ["bat_innings", "runs", "balls_faced", "not_outs", "_dismissals", "fifties",
              "hundreds", "fours", "sixes", "bowl_innings", "legal_balls_bowled",
              "runs_conceded", "wickets", "maidens"]
    perf[counts] = perf[counts].fillna(0).astype(int)

    perf["batting_average"] = _ratio(perf["runs"], perf["_dismissals"])
    perf["batting_strike_rate"] = _ratio(perf["runs"], perf["balls_faced"], 100)
    perf["economy"] = _ratio(perf["runs_conceded"], perf["legal_balls_bowled"], 6)
    perf["bowling_average"] = _ratio(perf["runs_conceded"], perf["wickets"])
    perf["bowling_strike_rate"] = _ratio(perf["legal_balls_bowled"], perf["wickets"])
    perf["highest_score"] = perf["highest_score"].astype("Int64")

    return perf.drop(columns="_dismissals").reset_index()
