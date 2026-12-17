"""Cell grids for the dashboard heatmaps: values, labels and tooltips.

Pure functions over query results, so the sample-size rules are tested
without Streamlit. A cell below its minimum sample is left empty (NaN), and its
tooltip says why, rather than being coloured from a handful of balls.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import pandas as pd


@dataclass
class Grid:
    z: pd.DataFrame        # colour values; NaN = empty cell
    text: pd.DataFrame     # label printed in each cell
    hover: pd.DataFrame    # tooltip per cell
    cells: int             # coloured cells
    centre: float = float("nan")   # reference value (match-up grid: pooled strike rate)


def _labels(values: pd.DataFrame, digits: int) -> pd.DataFrame:
    return values.apply(lambda col: col.map(lambda v: "" if pd.isna(v) else f"{v:.{digits}f}"))


def season_phase_grid(df: pd.DataFrame, phases: Sequence[str], min_balls: int,
                      what: str, digits: int) -> Grid:
    """Seasons down, phases across, from ``queries.phase_by_year`` rows."""
    years = sorted(df["year"].unique())
    shape = dict(index=years, columns=list(phases))
    val = df.pivot(index="year", columns="phase", values="value").reindex(**shape)
    balls = df.pivot(index="year", columns="phase", values="balls").reindex(**shape).fillna(0)
    z = val.where(balls >= min_balls)

    def tip(y, p):
        n = int(balls.at[y, p])
        if n < min_balls:
            return f"{y}, {p}<br>{n} balls: below the {min_balls}-ball minimum"
        return f"{y}, {p}<br>{what} <b>{val.at[y, p]:.{digits}f}</b><br>{n} balls"

    hover = pd.DataFrame([[tip(y, p) for p in phases] for y in years],
                         index=years, columns=list(phases))
    return Grid(z, _labels(z, digits), hover, int(z.notna().sum().sum()))


def matchup_grid(m: pd.DataFrame, batters: Sequence[str], bowlers: Sequence[str],
                 min_balls: int) -> Grid:
    """Batters down, bowlers across, from ``queries.matchup_matrix`` rows that
    carry ``batter`` and ``bowler`` names. Colour = strike rate minus the
    pooled strike rate of every pair that meets the minimum."""
    shape = dict(index=list(batters), columns=list(bowlers))
    piv = {c: m.pivot(index="batter", columns="bowler", values=c).reindex(**shape)
           for c in ("strike_rate", "balls", "runs", "dismissals")}
    enough = piv["balls"] >= min_balls
    ok = m[m["balls"] >= min_balls]
    pooled = ok["runs"].sum() * 100 / ok["balls"].sum() if not ok.empty else float("nan")
    z = (piv["strike_rate"] - pooled).where(enough)

    def tip(b, w):
        n = piv["balls"].at[b, w]
        if pd.isna(n):
            return f"{b} v {w}<br>never met under these filters"
        base = (f"{b} v {w}<br>{int(n)} balls, {int(piv['runs'].at[b, w])} runs, "
                f"{int(piv['dismissals'].at[b, w])} out")
        if n < min_balls:
            return base + f"<br>below the {min_balls}-ball minimum"
        return base + f"<br>strike rate <b>{piv['strike_rate'].at[b, w]:.0f}</b>"

    hover = pd.DataFrame([[tip(b, w) for w in bowlers] for b in batters],
                         index=list(batters), columns=list(bowlers))
    return Grid(z, _labels(piv["strike_rate"].where(enough), 0), hover,
                int(enough.sum().sum()), pooled)
