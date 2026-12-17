"""Overview: the dataset at a glance, a way to any player, and who leads it.

Every figure comes from the database through src.analytics.queries under the
filters in force. Leaders for every competition scope are sent to the page at
once, so switching scope or measure happens in the browser without a rerun.
"""

from __future__ import annotations

from datetime import date

import streamlit as st

from src.analytics.queries import Filters
from src.dashboard import ui
from src.dashboard.common import (COMPETITION_LABELS, current_filters, open_player,
                                  player_picker, run)

f = current_filters()
ov = run("overview")
meta = run("meta")
comps = run("competitions")
coverage = run("coverage_by_year")

COMP_NAMES = {"IPL": "Indian Premier League", "SMAT": "Syed Mushtaq Ali Trophy",
              "T20I": "India T20 internationals"}
TOP = 8
# qualifiers: the leaderboards' own minimums for runs and wickets; rate measures
# need a larger sample to mean something, and say so on the page
MEASURES = [
    dict(value="runs", label="Runs", unit="runs", digits=0, qual="Batters with 100+ balls faced"),
    dict(value="wickets", label="Wickets", unit="wickets", digits=0,
         qual="Bowlers with 120+ balls bowled"),
    dict(value="sr", label="Strike rate", unit="per 100 balls", digits=1,
         qual="Batters with 500+ balls faced"),
    dict(value="econ", label="Economy", unit="runs per over", digits=2, lowerBetter=True,
         qual="Bowlers with 600+ balls bowled"),
]
SEASON_QUAL = "Strike rate from 150+ balls faced, economy from 180+ balls bowled"


def _day(iso) -> str:
    """'2026-12-06' -> '6 Dec 2026'."""
    try:
        d = date.fromisoformat(str(iso)[:10])
        return f"{d.day} {d:%b %Y}"
    except ValueError:
        return str(iso or "")


def _rows(df, value: str, a: tuple, b: tuple, digits: int = 0) -> list[dict]:
    """Leaderboard rows for the page: id, name, the measure and two facts."""
    def show(v, d):
        return f"{v:,.{d}f}" if isinstance(v, (int, float)) else str(v)  # overs are "123.4"
    return [dict(id=int(r.player_id), name=r.name, v=round(float(getattr(r, value)), digits),
                 a=[a[0], show(getattr(r, a[1]), a[2])], b=[b[0], show(getattr(r, b[1]), b[2])])
            for r in df.head(TOP).itertuples()]


def _leaders(sf: Filters) -> dict:
    bat = run("batting_leaderboard", sf, 100)
    bowl = run("bowling_leaderboard", sf, 120)
    sr = bat[bat["balls"] >= 500].sort_values("strike_rate", ascending=False)
    econ = bowl[bowl["balls"] >= 600].sort_values("economy", ascending=True)
    return {
        "runs": _rows(bat, "runs", ("Innings", "innings", 0), ("Strike rate", "strike_rate", 1)),
        "wickets": _rows(bowl, "wickets", ("Innings", "innings", 0), ("Economy", "economy", 2)),
        "sr": _rows(sr, "strike_rate", ("Runs", "runs", 0), ("Balls", "balls", 0), 1),
        "econ": _rows(econ, "economy", ("Wickets", "wickets", 0), ("Overs", "overs", 1), 2),
    }


def _season(sf: Filters, year: int) -> list[dict]:
    """The latest season's leaders under the same scope (empty if no matches)."""
    yf = Filters(competitions=sf.competitions, year_from=year, year_to=year,
                 indian_only=sf.indian_only)
    bat = run("batting_leaderboard", yf, 1)
    bowl = run("bowling_leaderboard", yf, 1)
    out = []
    if not bat.empty:
        r = bat.iloc[0]
        out.append(dict(label="Most runs", id=int(r.player_id), name=r["name"], v=int(r.runs), unit="runs"))
    if not bowl.empty:
        r = bowl.iloc[0]
        out.append(dict(label="Most wickets", id=int(r.player_id), name=r["name"], v=int(r.wickets),
                        unit="wickets"))
    fast = bat[bat["balls"] >= 150].sort_values("strike_rate", ascending=False)
    if not fast.empty:
        r = fast.iloc[0]
        out.append(dict(label="Fastest scorer", id=int(r.player_id), name=r["name"],
                        v=round(float(r.strike_rate), 1), digits=1, unit="strike rate"))
    tight = bowl[bowl["balls"] >= 180].sort_values("economy")
    if not tight.empty:
        r = tight.iloc[0]
        out.append(dict(label="Best economy", id=int(r.player_id), name=r["name"],
                        v=round(float(r.economy), 2), digits=2, unit="per over"))
    return out


def _scope(codes: tuple, name: str, year: int) -> dict:
    sf = Filters(competitions=codes, year_from=f.year_from, year_to=f.year_to,
                 indian_only=f.indian_only)
    cov = coverage[coverage["competition"].isin(codes)
                   & coverage["year"].between(f.year_from, f.year_to)]
    per_year = cov.groupby("year")["matches"].sum()
    span = comps[comps["code"].isin(codes)]
    return dict(name=name, matches=int(per_year.sum()),
                seasons=[[int(y), int(n)] for y, n in per_year.items()],
                first=_day(span["first_match"].min()) if len(span) else "",
                last=_day(span["last_match"].max()) if len(span) else "",
                leaders=_leaders(sf), season=_season(sf, year))


# ---------------------------------------------------------------- masthead
last_match = meta.get("last_match_date")
ui.overview(dict(
    part="hero",
    title="Indian T20 cricket, ball by ball.",
    sub=(f"Every recorded delivery from the IPL, the Syed Mushtaq Ali Trophy and India's T20 "
         f"internationals, from {str(meta.get('first_match_date', ''))[:4]} to {_day(last_match)}."),
    stats=[
        dict(label="Matches", value=ov["matches"],
             note=", ".join(f"{COMPETITION_LABELS[c]} {n:,}" for c, n in zip(comps["code"], comps["matches"]))),
        dict(label="Deliveries", value=ov["deliveries"], note="Super overs kept apart"),
        dict(label="Indian players", value=ov["indian_players"], note=f"Of {ov['players']:,} who played"),
        dict(label="Data up to", text=_day(last_match), note=f"Downloaded {_day(meta.get('downloaded_on'))}"),
    ],
), key="ov_hero")

# ---------------------------------------------------------------- player search (native widgets)
with st.container(key="ov_search", horizontal=True, vertical_alignment="bottom", gap="small"):
    found = player_picker("Find a player", f, key="home_find")
    if found is not None:
        if st.button("Open profile", type="primary"):
            open_player("dashboard/profile.py", "prof_player", found)
        if st.button("Compare"):
            st.session_state["cmp_mode"] = "Batters"
            open_player("dashboard/compare.py", "cmp_a_bat", found)

# ---------------------------------------------------------------- leaders board
year = min(f.year_to, int(str(last_match)[:4])) if last_match else f.year_to
scopes = [dict(value="ALL", label="All")] if len(f.competitions) > 1 else []
scopes += [dict(value=c, label=COMPETITION_LABELS[c]) for c in COMPETITION_LABELS if c in f.competitions]
by_scope = {}
if len(f.competitions) > 1:
    by_scope["ALL"] = _scope(tuple(f.competitions), "All competitions", year)
for c in f.competitions:
    by_scope[c] = _scope((c,), COMP_NAMES.get(c, c), year)

action = ui.overview(dict(
    part="board",
    scopes=scopes, metrics=MEASURES, byScope=by_scope, year=year, seasonQual=SEASON_QUAL,
    years=list(range(f.year_from, f.year_to + 1)),
    span=f"{f.year_from}" if f.year_from == f.year_to else f"{f.year_from}\u2013{f.year_to}",
    note=("No match involving Afghanistan exists in the source, so India's T20I totals are "
          "understated; SMAT is incomplete in every season. Data & methodology lists every gap."),
    pages=[
        dict(page="dashboard/profile.py", label="Player profile",
             desc="One player's batting, bowling and recent form against the whole record."),
        dict(page="dashboard/compare.py", label="Player comparison",
             desc="Two players side by side, with tested next-innings forecasts."),
        dict(page="dashboard/batting.py", label="Batting",
             desc="Runs, tempo and consistency by competition and season."),
        dict(page="dashboard/bowling.py", label="Bowling",
             desc="Wickets, economy and control by competition, season and phase."),
        dict(page="dashboard/matchups.py", label="Batter vs bowler",
             desc="Head-to-head records and a grid of many match-ups."),
        dict(page="dashboard/phases.py", label="Match phases",
             desc="Powerplay, middle overs and death, season by season."),
        dict(page="dashboard/positions.py", label="Batting position",
             desc="Where in the order a batter has done best, and how sure that is."),
        dict(page="dashboard/explorer.py", label="Player explorer",
             desc="Every qualifying player on any two measures, with a CSV download."),
        dict(page="dashboard/models.py", label="Model report",
             desc="How well the forecasts test on seasons they never saw."),
        dict(page="dashboard/data.py", label="Data & methodology",
             desc="Sources, coverage, every gap and every definition."),
    ],
), key="ov_board")

if action:
    if action.get("type") == "player":
        open_player("dashboard/profile.py", "prof_player", int(action["id"]))
    elif action.get("type") == "page" and str(action.get("page", "")).startswith("dashboard/"):
        st.switch_page(action["page"])
