"""Overview: the record at a glance, a way to any player, and who leads it.

Every figure comes from the database through src.analytics.queries under the
filters in force (the season trend reads the same tables with one aggregate,
below). The ticker shows records from the whole stored history, labelled as
such: nothing on this page is a live score. Data for every competition scope
is sent at once, so switching scope or measure happens in the browser
without a rerun.
"""

from __future__ import annotations

from contextlib import closing
from datetime import date

import pandas as pd
import streamlit as st

from src.analytics.queries import Filters
from src.dashboard import ui
from src.dashboard.common import (COMPETITION_LABELS, connect, current_filters, open_player,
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
TRENDS = [
    dict(value="sr", label="Scoring rate", unit="runs per 100 balls", digits=1,
         qual="Runs off the bat per 100 balls faced, every batter.",
         desc="The pace of batting, season by season: runs off the bat for every 100 legal "
              "balls faced. Extras are not counted."),
    dict(value="six", label="Sixes", unit="sixes per match", digits=1,
         qual="Sixes per match, every batter.",
         desc="How often the ball cleared the rope: all sixes hit in a season, divided by "
              "the matches recorded that season."),
    dict(value="m", label="Matches", unit="matches", digits=0,
         qual="Matches recorded per season.",
         desc="How much of each season the record holds. Partial seasons are listed on "
              "the Data & methodology page."),
]
SEASON_QUAL = "Strike rate from 150+ balls faced, economy from 180+ balls bowled"


def _day(iso) -> str:
    """'2026-12-06' -> '6 Dec 2026'."""
    try:
        d = date.fromisoformat(str(iso)[:10])
        return f"{d.day} {d:%b %Y}"
    except ValueError:
        return str(iso or "")


def _span(a: int, b: int) -> str:
    return f"{a}" if a == b else f"{a}–{b}"


@st.cache_data(show_spinner=False)
def _season_batting() -> pd.DataFrame:
    """Runs, legal balls faced and sixes per competition and calendar year,
    every batter (read-only; the same tables and year rule as the queries)."""
    with closing(connect()) as conn:
        return pd.read_sql_query("""
            SELECT c.code AS competition, CAST(substr(m.match_date, 1, 4) AS INTEGER) AS year,
                   SUM(b.runs) AS runs, SUM(b.balls_faced) AS balls, SUM(b.sixes) AS sixes
            FROM batting_stats b
            JOIN matches m ON m.match_id = b.match_id
            JOIN competitions c ON c.competition_id = m.competition_id
            GROUP BY c.code, year""", conn)


def _rows(df, value: str, a: tuple, b: tuple, digits: int = 0) -> list[dict]:
    """Leaderboard rows for the page: id, name, the measure and two facts."""
    def show(v, d):
        return f"{v:,.{d}f}" if isinstance(v, (int, float)) else str(v)  # overs are "123.4"
    return [dict(id=int(r.player_id), name=r.name, v=round(float(getattr(r, value)), digits),
                 a=[a[0], show(getattr(r, a[1]), a[2])], b=[b[0], show(getattr(r, b[1]), b[2])])
            for r in df.head(TOP).itertuples()]


def _boards(sf: Filters):
    bat = run("batting_leaderboard", sf, 100)
    bowl = run("bowling_leaderboard", sf, 120)
    return bat, bowl, bat[bat["balls"] >= 500].sort_values("strike_rate", ascending=False), \
        bowl[bowl["balls"] >= 600].sort_values("economy", ascending=True)


def _leaders(sf: Filters) -> dict:
    bat, bowl, sr, econ = _boards(sf)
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


def _trend(codes: tuple) -> list[dict]:
    """Per season: scoring rate, sixes per match and matches, for these competitions."""
    bat = _season_batting()
    bat = bat[bat["competition"].isin(codes) & bat["year"].between(f.year_from, f.year_to)]
    m = coverage[coverage["competition"].isin(codes) & coverage["year"].between(f.year_from, f.year_to)]
    per = bat.groupby("year")[["runs", "balls", "sixes"]].sum().join(m.groupby("year")["matches"].sum(), how="outer")
    return [dict(y=int(y), m=int(r.matches or 0),
                 sr=round(r.runs * 100 / r.balls, 1) if r.balls else None,
                 six=round(r.sixes / r.matches, 1) if r.matches else None)
            for y, r in per.fillna(0).iterrows() if r.matches]


def _scope(codes: tuple, name: str, year: int) -> dict:
    sf = Filters(competitions=codes, year_from=f.year_from, year_to=f.year_to,
                 indian_only=f.indian_only)
    return dict(name=name, leaders=_leaders(sf), season=_season(sf, year), trend=_trend(codes))


# ---------------------------------------------------------------- what is in force
last_match = meta.get("last_match_date")
first_year = int(str(meta.get("first_match_date", f.year_from))[:4])
last_year = int(str(last_match)[:4]) if last_match else f.year_to
year = min(f.year_to, last_year)
span = _span(max(f.year_from, first_year), min(f.year_to, last_year))
in_force = tuple(f.competitions) or tuple(COMPETITION_LABELS)
all_sf = Filters(competitions=in_force, year_from=f.year_from, year_to=f.year_to, indian_only=f.indian_only)


# ---------------------------------------------------------------- the records ticker
def _ticker() -> list[dict]:
    """Records from the stored history under the filters in force. Every item
    names its span: these are records, not live scores."""
    bat, bowl, sr, econ = _boards(all_sf)
    every = run("batting_leaderboard", all_sf, 1)    # one innings is enough for a record
    items = []

    def add(k, df, col, unit, fmt="{:,.0f}"):
        if not df.empty and df.iloc[0][col] > 0:
            r = df.iloc[0]
            items.append(dict(k=k, who=r["name"], id=int(r.player_id), v=fmt.format(r[col]), unit=unit))
    add("Most runs", bat, "runs", "runs")
    add("Most wickets", bowl, "wickets", "wickets")
    add("Highest score", every.sort_values("highest", ascending=False), "highest", "in one innings")
    add("Most sixes", every.sort_values("sixes", ascending=False), "sixes", "sixes")
    add("Fastest scorer", sr, "strike_rate", "per 100 balls, 500+ faced", "{:.1f}")
    add("Best economy", econ, "economy", "per over, 600+ bowled", "{:.2f}")
    add("Most hundreds", every.sort_values(["hundreds", "runs"], ascending=False), "hundreds", "hundreds")
    add("Most four-wicket hauls", bowl.sort_values(["four_wkt_hauls", "wickets"], ascending=False),
        "four_wkt_hauls", "times")
    for c in in_force:
        cov = coverage[(coverage["competition"] == c) & coverage["year"].between(f.year_from, f.year_to)]
        if len(cov):
            items.append(dict(k=COMP_NAMES.get(c, c), who=_span(int(cov.year.min()), int(cov.year.max())),
                              v=f"{int(cov.matches.sum()):,}", unit="matches"))
    for s in _season(all_sf, year)[:2]:
        items.append(dict(k=f"{year} season, {s['label'].lower()}", who=s["name"], id=s["id"],
                          v=f"{s['v']:,}", unit=s["unit"]))
    return items


# ---------------------------------------------------------------- coverage
def _coverage() -> list[dict]:
    out = []
    for c in in_force:
        cov = coverage[(coverage["competition"] == c) & coverage["year"].between(f.year_from, f.year_to)]
        if cov.empty:
            continue
        out.append(dict(code=c, short=COMPETITION_LABELS[c], name=COMP_NAMES.get(c, c),
                        matches=int(cov.matches.sum()),
                        span=_span(int(cov.year.min()), int(cov.year.max())),
                        perYear=[[int(y), int(n)] for y, n in zip(cov.year, cov.matches)]))
    return out


years = list(range(max(f.year_from, first_year), min(f.year_to, last_year) + 1))
cov_rows = _coverage()
in_range = coverage[coverage["competition"].isin(in_force) & coverage["year"].between(f.year_from, f.year_to)]
deliveries = int(in_range["deliveries"].sum())
n_seasons = len(years)
n_comps = len(cov_rows)
NUMBER_WORDS = {1: "One", 2: "Two", 3: "Three"}

ui.overview(dict(
    part="hero",
    kicker="Indian T20 cricket, ball by ball",
    lines=["Beyond", "the score."],
    lede=(f"Every recorded delivery of the IPL, the Syed Mushtaq Ali Trophy and India's T20 "
          f"internationals, from {first_year} to {_day(last_match)}. Pick any player and see "
          f"how, when and against whom the runs and wickets came."),
    stats=[
        dict(label="Matches", value=ov["matches"]),
        dict(label="Deliveries", value=ov["deliveries"]),
        dict(label="Indian players", value=ov["indian_players"]),
        dict(label="Data up to", text=_day(last_match)),
    ],
    ticker=dict(label=f"Records, {span}", items=_ticker()),
    scale=dict(
        title=[f"{n_seasons} seasons.",
               f"{NUMBER_WORDS.get(n_comps, n_comps)} competition{'s' if n_comps != 1 else ''}."],
        deliveries=deliveries,
        note=(f"deliveries from {_span(years[0], years[-1]) if years else span}, each with its batter, "
              f"bowler, runs and outcome. Bars show matches recorded per season."),
        years=years, comps=cov_rows),
    find=dict(title="Find any player.",
              sub=f"{ov['players']:,} players have batted or bowled in the record. Type a name."),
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

# ---------------------------------------------------------------- leaders, trends, the way on
scopes = [dict(value="ALL", label="All")] if len(f.competitions) > 1 else []
scopes += [dict(value=c, label=COMPETITION_LABELS[c]) for c in COMPETITION_LABELS if c in f.competitions]
by_scope = {}
if len(f.competitions) > 1:
    by_scope["ALL"] = _scope(tuple(f.competitions), "All competitions", year)
for c in f.competitions:
    by_scope[c] = _scope((c,), COMP_NAMES.get(c, c), year)

action = ui.overview(dict(
    part="board",
    scopes=scopes, metrics=MEASURES, trendMetrics=TRENDS, byScope=by_scope, year=year,
    seasonQual=SEASON_QUAL, years=years, span=span,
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
