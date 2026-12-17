"""Recent form: a player's last N innings set against their whole record.

Inputs are the date-ordered per-innings tables from ``queries.batting_innings``
and ``queries.bowling_innings`` (already restricted by the dashboard filters).
Rates are totals over totals, as everywhere else. A window is only reported
when the player has at least that many innings, so "last 20" never quietly
means "last 7".
"""

from __future__ import annotations

from typing import Sequence

import numpy as np
import pandas as pd

WINDOWS: tuple[int, ...] = (5, 10, 20)
RECORD = "Whole record"


def _rate(num: float, den: float, scale: float = 1.0, digits: int = 2) -> float:
    return round(num * scale / den, digits) if den else np.nan


def _batting_row(label: str, inns: pd.DataFrame) -> dict:
    runs, balls = int(inns["runs"].sum()), int(inns["balls"].sum())
    outs = int((inns["dismissal"] != "not out").sum())
    return {"window": label, "innings": len(inns), "runs": runs, "balls": balls, "outs": outs,
            "runs_per_innings": _rate(runs, len(inns), digits=1),
            "average": _rate(runs, outs), "strike_rate": _rate(runs, balls, 100)}


def _bowling_row(label: str, inns: pd.DataFrame) -> dict:
    balls, runs = int(inns["balls"].sum()), int(inns["runs"].sum())
    wickets = int(inns["wickets"].sum())
    return {"window": label, "innings": len(inns), "balls": balls, "runs": runs,
            "wickets": wickets, "wickets_per_innings": _rate(wickets, len(inns)),
            "economy": _rate(runs, balls, 6), "average": _rate(runs, wickets),
            "strike_rate": _rate(balls, wickets)}


def _form(innings: pd.DataFrame, row, windows: Sequence[int], compare: dict) -> pd.DataFrame:
    if innings.empty:
        return pd.DataFrame()
    rows = [row(f"Last {n}", innings.tail(n)) for n in windows if len(innings) >= n]
    rows.append(row(RECORD, innings))
    df = pd.DataFrame(rows)
    record = df.iloc[-1]
    for col, out in compare.items():
        df[out] = (df[col] - record[col]).round(2)
    return df


def batting_form(innings: pd.DataFrame, windows: Sequence[int] = WINDOWS) -> pd.DataFrame:
    """Last-N windows plus the whole record, with the gap to the record for
    strike rate and runs per innings (runs per innings rather than average:
    over 5 innings a not-out swings the average wildly)."""
    return _form(innings, _batting_row, windows,
                 {"strike_rate": "sr_vs_record", "runs_per_innings": "rpi_vs_record"})


def bowling_form(innings: pd.DataFrame, windows: Sequence[int] = WINDOWS) -> pd.DataFrame:
    """Last-N windows plus the whole record, with the gap to the record for
    economy and wickets per innings."""
    return _form(innings, _bowling_row, windows,
                 {"economy": "econ_vs_record", "wickets_per_innings": "wpi_vs_record"})
