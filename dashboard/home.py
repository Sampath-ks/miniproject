"""Home: what the system is and what data it holds."""

import streamlit as st

from src.dashboard.common import (COMPETITION_LABELS, current_filters, fmt, metric_row, run)

st.title("🏏 Cricket Performance Analytics")
st.markdown(
    "Ball-by-ball analysis of **Indian T20 cricketers** across the **IPL**, the "
    "**Syed Mushtaq Ali Trophy** and **India's T20 internationals**, with one player "
    "identity across all three competitions."
)

ov = run("overview")
metric_row([("Matches", ov["matches"]), ("Deliveries", ov["deliveries"]),
            ("Players", ov["players"]), ("Indian players", ov["indian_players"]),
            ("Teams", ov["teams"])])

st.subheader("Competitions")
comps = run("competitions")
comps["code"] = comps["code"].map(COMPETITION_LABELS)
st.dataframe(comps.rename(columns={"code": "Competition", "name": "Full name",
                                   "matches": "Matches", "first_match": "First match",
                                   "last_match": "Last match"}),
             hide_index=True, width="stretch")

st.subheader("Top performers (current filters)")
f = current_filters()
left, right = st.columns(2)
with left:
    st.markdown("**Most runs**")
    bat = run("batting_leaderboard", f, 100).head(10)
    st.dataframe(bat[["name", "innings", "runs", "average", "strike_rate"]]
                 .rename(columns={"name": "Player", "innings": "Inns", "runs": "Runs",
                                  "average": "Avg", "strike_rate": "SR"}),
                 hide_index=True, width="stretch")
with right:
    st.markdown("**Most wickets**")
    bowl = run("bowling_leaderboard", f, 120).head(10)
    st.dataframe(bowl[["name", "innings", "wickets", "economy", "average"]]
                 .rename(columns={"name": "Player", "innings": "Inns", "wickets": "Wkts",
                                  "economy": "Econ", "average": "Avg"}),
                 hide_index=True, width="stretch")

st.subheader("What you can explore")
st.markdown(
    """
| Page | Question it answers |
|---|---|
| **Batting analysis** | How many runs, how fast, how consistent, and how does the player get out? |
| **Bowling analysis** | Wickets, economy, strike rate and how the bowler takes wickets |
| **Player comparison** | How do two players compare across competitions and seasons? |
| **Batter vs bowler** | Who dominates a specific match-up? |
| **Match phases** | Who performs in the powerplay, middle overs and at the death? |
| **Best batting position** | Where in the order does a batter perform best? |
"""
)
st.caption(f"Filters apply to every page. Currently: {', '.join(f.competitions)} · "
           f"{f.year_from}-{f.year_to} · {'Indian players only' if f.indian_only else 'all players'}. "
           f"Database: {fmt(ov['deliveries'])} deliveries.")
