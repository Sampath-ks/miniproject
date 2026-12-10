"""Feature 3 - Player comparison (statistics; ML prediction comes later)."""

import pandas as pd
import plotly.express as px
import streamlit as st

from src.dashboard.common import (chart, current_filters, empty_note, player_name,
                                  player_picker, run, style_fig, table)

st.title("Player comparison")
f = current_filters()

mode = st.radio("Compare as", ["Batters", "Bowlers"], horizontal=True)
role = "bat" if mode == "Batters" else "bowl"
c1, c2 = st.columns(2)
with c1:
    a = player_picker("Player A", f, role, default="V Kohli" if role == "bat" else "JJ Bumrah",
                      key=f"cmp_a_{role}")
with c2:
    b = player_picker("Player B", f, role, default="RG Sharma" if role == "bat" else "YS Chahal",
                      key=f"cmp_b_{role}")

if a is None or b is None:
    st.stop()
if a == b:
    st.info("Pick two different players.")
    st.stop()

name_a, name_b = player_name(a), player_name(b)
COLORS = {name_a: "#2563EB", name_b: "#F97316"}

if role == "bat":
    sa, sb = run("batting_summary", a, f), run("batting_summary", b, f)
    metrics = [("innings", "Innings", False), ("runs", "Runs", False),
               ("average", "Average", False), ("strike_rate", "Strike rate", False),
               ("fifties", "50s", False), ("hundreds", "100s", False),
               ("boundary_pct", "Boundary %", False), ("dot_pct", "Dot %", True)]
    yearly_q, trend_y, trend_title = "batting_by_year", "runs", "Runs per year"
    phase_q, phase_y = "batting_by_phase", "strike_rate"
else:
    sa, sb = run("bowling_summary", a, f), run("bowling_summary", b, f)
    metrics = [("innings", "Innings", False), ("wickets", "Wickets", False),
               ("economy", "Economy", True), ("average", "Average", True),
               ("strike_rate", "Strike rate", True), ("dot_pct", "Dot %", False),
               ("four_wkt_hauls", "4-wicket hauls", False)]
    yearly_q, trend_y, trend_title = "bowling_by_year", "wickets", "Wickets per year"
    phase_q, phase_y = "bowling_by_phase", "economy"

ta = sa[sa["competition"] == "All"]
tb = sb[sb["competition"] == "All"]
if ta.empty or tb.empty:
    empty_note("records for one of the players")
    st.stop()
ta, tb = ta.iloc[0], tb.iloc[0]

# head-to-head scorecard: highlight the better value per metric
rows = []
for key, label, lower_is_better in metrics:
    va, vb = ta.get(key), tb.get(key)
    better = ""
    if pd.notna(va) and pd.notna(vb) and va != vb and key != "innings":
        better = name_a if (va < vb) == lower_is_better else name_b
    rows.append({"Metric": label, name_a: va, name_b: vb, "Better": better})
st.markdown("##### Overall (current filters)")
st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

wins_a = sum(r["Better"] == name_a for r in rows)
wins_b = sum(r["Better"] == name_b for r in rows)
st.caption(f"{name_a} leads on {wins_a} metrics, {name_b} on {wins_b}. "
           "Lower is better for economy, average and strike rate when bowling, and dot % when batting.")

# per-competition side by side
both = pd.concat([sa.assign(player=name_a), sb.assign(player=name_b)])
by_comp = both[both["competition"] != "All"]
c1, c2 = st.columns(2)
first_metric = "average" if role == "bat" else "wickets"
second_metric = "strike_rate" if role == "bat" else "economy"
for col, metric in ((c1, first_metric), (c2, second_metric)):
    with col:
        fig = px.bar(by_comp, x="competition", y=metric, color="player", barmode="group",
                     color_discrete_map=COLORS, text_auto=True,
                     title=f"{metric.replace('_', ' ').title()} by competition")
        chart(style_fig(fig, 340))

# trend over time
ya = run(yearly_q, a, f).assign(player=name_a)
yb = run(yearly_q, b, f).assign(player=name_b)
years = pd.concat([ya, yb])
if not years.empty:
    fig = px.line(years, x="year", y=trend_y, color="player", markers=True,
                  color_discrete_map=COLORS, title=trend_title)
    chart(style_fig(fig, 360))

# phase profile
pa = run(phase_q, a, f).assign(player=name_a)
pb = run(phase_q, b, f).assign(player=name_b)
phases = pd.concat([pa, pb])
if not phases.empty:
    fig = px.bar(phases, x="phase", y=phase_y, color="player", barmode="group",
                 color_discrete_map=COLORS, text_auto=True,
                 title=f"{phase_y.replace('_', ' ').title()} by match phase")
    chart(style_fig(fig, 340))

with st.expander("Full tables"):
    st.markdown(f"**{name_a}**")
    table(sa, {c: c for c in sa.columns})
    st.markdown(f"**{name_b}**")
    table(sb, {c: c for c in sb.columns})

st.caption("ML performance prediction for comparisons is planned once feasibility is validated.")
