"""Overview: what the data is, how fresh, who leads it, and a way into every analysis."""

from datetime import date

import streamlit as st

from src.dashboard import theme
from src.dashboard.common import (COMPETITION_COLORS, bar, chart,
                                  current_filters, fmt, hbar, hchart, open_player,
                                  player_picker, run, table)

ov = run("overview")
meta = run("meta")
comps = run("competitions")
f = current_filters()


def _day(iso) -> str:
    """'2026-12-06' -> '6 Dec 2026' (the raw value if it is not a date)."""
    try:
        d = date.fromisoformat(str(iso)[:10])
        return f"{d.day} {d:%b %Y}"
    except ValueError:
        return str(iso or "-")


last_match = meta.get("last_match_date")
by_comp = " · ".join(f"{c} {n:,}" for c, n in zip(comps["code"], comps["matches"]))

# ---------------------------------------------------------------- masthead + search
theme.hero(
    "Indian T20 cricket, ball by ball.",
    f"{ov['matches']:,} matches and {ov['deliveries']:,} deliveries from the IPL, the Syed "
    f"Mushtaq Ali Trophy and India's T20 internationals, up to {_day(last_match)}.",
    eyebrow="Cricket Performance Analytics",
)
c_find, c_open, _ = st.columns([1.4, 1.1, 1.5], vertical_alignment="bottom")
with c_find:
    found = player_picker("Find a player", f, key="home_find")
if found is not None and c_open.button("Open profile", type="primary", width="stretch"):
    open_player("dashboard/profile.py", "prof_player", found)

theme.tiles([
    ("Matches", fmt(ov["matches"]), by_comp),
    ("Deliveries", fmt(ov["deliveries"]), "every ball, super overs kept apart"),
    ("Indian players", fmt(ov["indian_players"]), f"of {ov['players']:,} who played"),
    ("Data up to", _day(last_match), f"downloaded {_day(meta.get('downloaded_on'))}"),
], hero_size=True)

# ---------------------------------------------------------------- leaders
theme.section("Leaders", "under the current filters")
left, right = st.columns(2, gap="large")
with left:
    bat = run("batting_leaderboard", f, 100).head(10)
    if not bat.empty:
        hchart(hbar(bat, "runs", "name", title="Most runs", fmt_spec=",.0f", height=400),
               key="home_runs")
with right:
    bowl = run("bowling_leaderboard", f, 120).head(10)
    if not bowl.empty:
        hchart(hbar(bowl, "wickets", "name", title="Most wickets", fmt_spec=",.0f", height=400),
               key="home_wkts")
theme.chart_note("batters with 100+ balls faced, bowlers with 120+ balls bowled")

# ---------------------------------------------------------------- index of analyses
ANALYSES = [
    ("dashboard/profile.py", "Player profile",
     "One player's batting, bowling and last 5, 10 or 20 innings against the whole record."),
    ("dashboard/batting.py", "Batting",
     "Runs, tempo and consistency by competition and season; how innings end."),
    ("dashboard/bowling.py", "Bowling",
     "Wickets, economy and control by competition, season and phase."),
    ("dashboard/compare.py", "Player comparison",
     "Two players side by side, with tested next-innings forecasts and their ranges."),
    ("dashboard/matchups.py", "Batter vs bowler",
     "Head-to-head records, and a grid of many match-ups where samples allow."),
    ("dashboard/phases.py", "Match phases",
     "Powerplay, middle overs and death, season by season."),
    ("dashboard/positions.py", "Batting position",
     "Where in the order a batter has done best so far, and how sure that is."),
    ("dashboard/explorer.py", "Player explorer",
     "Every qualifying player on any two measures, with a CSV download."),
]
theme.section("Analyses")
# row by row, so the reading order survives when the columns stack on a phone
with st.container(gap="small"):
    for row in range(0, len(ANALYSES), 2):
        for col, (page, label, desc) in zip(st.columns(2, gap="small"), ANALYSES[row:row + 2]):
            with col:
                st.page_link(page, label=label)
                st.markdown(f'<div class="ix-desc">{desc}</div>', unsafe_allow_html=True)

# ---------------------------------------------------------------- coverage and limits
theme.section("Coverage and limits")
c1, c2 = st.columns([1, 1.4], gap="large")
with c1:
    chart(bar(comps, "code", "matches", color="code", color_map=COMPETITION_COLORS, title="Matches", height=280,
              fmt_spec=","), key="home_comps")
with c2:
    table(comps, {"code": "Code", "name": "Competition", "matches": "Matches",
                  "first_match": "First match", "last_match": "Last match"})
    theme.state("coverage", "No match involving Afghanistan exists in the source, so India's "
                            "T20I totals are understated; SMAT is incomplete in every season.")
    st.page_link("dashboard/data.py", label="Data & methodology: every gap and definition")
