"""Payload builders for the analysis pages' blocks (``ui.block``).

Pages compute their numbers with the existing queries; these helpers only
shape those numbers for the browser: NaN becomes None, names become display
lines, frames become rows. Nothing here calculates a statistic.
"""

from __future__ import annotations

import math
from typing import Any, Iterable, Optional

import pandas as pd

from src.dashboard import ui
from src.dashboard.common import COMPETITION_LABELS, run


def num(v: Any) -> Optional[float]:
    """A JSON-safe number: None for missing or NaN."""
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) or math.isinf(f) else f


def name_lines(name: str, width: int = 12) -> list[str]:
    """A player's name as display lines: one line when short, otherwise split
    at the last space so the masthead never runs off the screen."""
    if len(name) <= width or " " not in name:
        return [name]
    first, last = name.rsplit(" ", 1)
    return [first, last]


def identity_facts(pid: int) -> tuple[dict, list[dict]]:
    """The player's identity (over the whole database, not the filters) and
    the facts shown under their name."""
    who = run("player_identity", pid)
    span = f"{(who['first_match'] or '')[:4]}\u2013{(who['last_match'] or '')[:4]}"
    facts = [dict(k="Career span", v=span), dict(k="Matches", v=f"{who['matches']:,}")]
    for c, n in who["competitions"].items():
        facts.append(dict(k=COMPETITION_LABELS.get(c, c), v=f"{n:,} matches"))
    if who["last_team"]:
        facts.append(dict(k="Latest team", v=who["last_team"]))
    return who, facts


def masthead(key: str, lines: list[str], kicker: str = "", lede: str = "",
             facts: Optional[list[dict]] = None, size: str = "l") -> None:
    ui.block("masthead", key, lines=lines, kicker=kicker, lede=lede, facts=facts or [], size=size)


def figures(key: str, items: list[dict], lead: bool = False, count: bool = True,
            head: Optional[dict] = None, space: str = "") -> None:
    ui.block("figures", key, items=items, lead=lead, count=count, head=head, space=space)


def fig(label: str, value: Any, digits: int = 0, unit: str = "", note: str = "",
        accent: bool = False, text: Optional[str] = None) -> dict:
    d = dict(label=label, value=num(value), digits=digits, unit=unit, note=note, accent=accent)
    if text is not None:
        d["text"] = text
    return d


def bars_from(df: pd.DataFrame, x: str, y: str, *, label: Optional[str] = None,
              tip=None, hl: Optional[Iterable] = None) -> list[dict]:
    """Rows of ``df`` as bars (x key, value, optional label, tooltip, highlight)."""
    hl = set(hl or [])
    out = []
    for r in df.itertuples(index=False):
        xv = getattr(r, x)
        xv = int(xv) if isinstance(xv, (int, float)) and float(xv).is_integer() else str(xv)
        b = dict(x=xv, v=num(getattr(r, y)), hl=xv in hl)
        if label:
            b["label"] = str(getattr(r, label))
        if tip:
            b["tip"] = tip(r)
        out.append(b)
    return out


def rank_rows(df: pd.DataFrame, metrics: list[str], id_col: str = "player_id",
              name_col: str = "name") -> list[dict]:
    rows = []
    for r in df.to_dict("records"):
        rid = r.get(id_col)
        rows.append(dict(id=int(rid) if id_col == "player_id" else str(rid), name=str(r[name_col]),
                         m={k: num(r.get(k)) for k in metrics}))
    return rows


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _plain(html: str) -> str:
    """Tooltip HTML from ``grids`` as plain text: line breaks become ', '."""
    import re
    return re.sub(r"<[^>]+>", "", str(html).replace("<br>", ", "))


def heat_rows(grid, scale: Optional[float] = None, row_label=str) -> list[dict]:
    """A ``grids.Grid`` as heat rows: each cell's colour value divided by
    ``scale`` (so it runs -1..1), its printed label and its tooltip. Empty
    cells stay empty."""
    z = grid.z
    lim = scale or float(z.abs().max().max()) or 1.0
    rows = []
    for idx in z.index:
        cells = []
        for col in z.columns:
            v = z.at[idx, col]
            cells.append(None if pd.isna(v) else dict(v=float(v) / lim, text=str(grid.text.at[idx, col]),
                                                      tip=_plain(grid.hover.at[idx, col])))
        rows.append(dict(label=row_label(idx), cells=cells))
    return rows
