"""Overview: hero, dataset scale, leaders and what each page answers."""

import streamlit as st

from src.dashboard import theme
from src.dashboard.common import (COMPETITION_COLORS, bar, chart, current_filters, fmt, hbar,
                                  hchart, open_player, player_picker, run, table)

ov = run("overview")
f = current_filters()

theme.hero(
    "Every ball. Every innings. One record.",
    "Ball-by-ball performance analytics for Indian T20 cricketers across the IPL, the "
    "Syed Mushtaq Ali Trophy and India's T20 internationals.",
    eyebrow="Cricket Performance Analytics",
)

theme.tiles([
    ("Matches", fmt(ov["matches"])),
    ("Deliveries", fmt(ov["deliveries"])),
    ("Indian players", fmt(ov["indian_players"])),
    ("Competitions", "3", "IPL · SMAT · T20I"),
], hero_size=True)

theme.section("Find a player", "profile, recent form and links to the full records")
c_find, c_open, _ = st.columns([1.4, 0.7, 1.9], vertical_alignment="bottom")
with c_find:
    found = player_picker("Player", f, key="home_find")
if found is not None and c_open.button("Open profile", type="primary", width="stretch"):
    open_player("dashboard/profile.py", "prof_player", found)

theme.section("Leaders", f"{', '.join(f.competitions)} · {f.year_from}–{f.year_to}")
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

theme.section("Coverage")
comps = run("competitions")
c1, c2 = st.columns([1, 1.4], gap="large")
with c1:
    fig = bar(comps, "code", "matches", color="code", color_map=COMPETITION_COLORS,
              title="Matches by competition", height=300, fmt_spec=",")
    chart(fig, key="home_comps")
with c2:
    table(comps, {"code": "Code", "name": "Competition", "matches": "Matches",
                  "first_match": "First match", "last_match": "Last match"})

theme.section("What you can explore")
st.markdown(
    """
| Page | Question it answers |
|---|---|
| **Player profile** | One player's batting, bowling and recent form against their whole record |
| **Batting** | How many runs, how fast, how consistently, and how a batter gets out |
| **Bowling** | Wickets, economy and strike rate, and how a bowler takes wickets |
| **Player comparison** | Two players side by side, with a machine-learning forecast of the next innings |
| **Batter vs bowler** | Who wins a specific match-up, and a grid of many match-ups at once |
| **Match phases** | Who performs in the powerplay, the middle overs and at the death |
| **Batting position** | Where in the order a batter performs best |
| **Player explorer** | Every qualifying player on any two measures, with a CSV download |
"""
)
