"""Feature 5 - Match phase analysis (powerplay / middle / death)."""

import plotly.express as px
import streamlit as st

from src.dashboard.common import (PHASE_COLORS, chart, current_filters, empty_note,
                                  player_picker, run, style_fig, table)

st.title("Match phases")
st.caption("Powerplay = overs 1-6 · Middle = overs 7-15 · Death = overs 16-20. "
           "Super overs are excluded.")
f = current_filters()

tab_player, tab_board = st.tabs(["Player by phase", "Phase leaderboards"])

with tab_player:
    role_label = st.radio("Role", ["Batting", "Bowling"], horizontal=True, key="ph_role")
    role = "bat" if role_label == "Batting" else "bowl"
    pid = player_picker("Player", f, role, default="V Kohli" if role == "bat" else "JJ Bumrah",
                        key=f"ph_player_{role}")
    if pid is not None:
        if role == "bat":
            df = run("batting_by_phase", pid, f)
            charts = [("strike_rate", "Strike rate"), ("average", "Average"),
                      ("boundary_pct", "Boundary %"), ("dot_pct", "Dot %")]
            cols = {"phase": "Phase", "runs": "Runs", "balls": "Balls", "outs": "Outs",
                    "average": "Avg", "strike_rate": "SR", "fours": "4s", "sixes": "6s",
                    "dot_pct": "Dot %", "boundary_pct": "Boundary %"}
            share_col = "runs"
        else:
            df = run("bowling_by_phase", pid, f)
            charts = [("economy", "Economy"), ("wickets", "Wickets"),
                      ("strike_rate", "Balls per wicket"), ("dot_pct", "Dot %")]
            cols = {"phase": "Phase", "overs": "Overs", "runs": "Runs", "wickets": "Wkts",
                    "economy": "Econ", "average": "Avg", "strike_rate": "SR",
                    "dot_pct": "Dot %", "fours": "4s", "sixes": "6s"}
            share_col = "balls"

        if df.empty:
            empty_note()
        else:
            table(df, cols)
            c1, c2 = st.columns(2)
            for i, (metric, title) in enumerate(charts):
                with (c1 if i % 2 == 0 else c2):
                    fig = px.bar(df, x="phase", y=metric, color="phase", text_auto=True,
                                 color_discrete_map=PHASE_COLORS, title=title)
                    fig.update_layout(showlegend=False)
                    chart(style_fig(fig, 300))
            share = "runs scored" if role == "bat" else "balls bowled"
            fig = px.pie(df, names="phase", values=share_col, hole=0.55, color="phase",
                         color_discrete_map=PHASE_COLORS, title=f"Share of {share}")
            chart(style_fig(fig, 320))

with tab_board:
    c1, c2, c3 = st.columns(3)
    phase = c1.selectbox("Phase", ["powerplay", "middle", "death"], format_func=str.title)
    role_label = c2.selectbox("Role", ["Batting", "Bowling"], key="ph_board_role")
    min_balls = c3.number_input("Minimum balls", 30, 3000, 180, step=30)
    role = "bat" if role_label == "Batting" else "bowl"
    board = run("phase_leaderboard", f, phase, role, int(min_balls)).head(25)
    if board.empty:
        empty_note("players")
    elif role == "bat":
        st.markdown(f"**Fastest scorers in the {phase}** (by strike rate)")
        table(board, {"name": "Player", "runs": "Runs", "balls": "Balls", "outs": "Outs",
                      "average": "Avg", "strike_rate": "SR", "boundaries": "Boundaries"})
        fig = px.bar(board.head(15).iloc[::-1], x="strike_rate", y="name", orientation="h",
                     text_auto=True, title="Top 15 strike rates")
        fig.update_traces(marker_color=PHASE_COLORS[phase])
        chart(style_fig(fig, 480))
    else:
        st.markdown(f"**Most economical in the {phase}**")
        table(board, {"name": "Player", "overs": "Overs", "runs": "Runs", "wickets": "Wkts",
                      "economy": "Econ", "average": "Avg", "strike_rate": "SR"})
        fig = px.bar(board.head(15).iloc[::-1], x="economy", y="name", orientation="h",
                     text_auto=True, title="Top 15 economy rates")
        fig.update_traces(marker_color=PHASE_COLORS[phase])
        chart(style_fig(fig, 480))
