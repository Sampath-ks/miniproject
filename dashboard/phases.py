"""Feature 5 - Match phase analysis (powerplay / middle / death)."""

import streamlit as st

from src.dashboard import theme
from src.dashboard.common import (PHASE_COLORS, bar, chart, current_filters, empty_note, hbar,
                                  hchart, player_picker, run, share_bars, table)

theme.page_header("Match phases",
                  "Powerplay (overs 1-6), middle overs (7-15) and death (16-20). "
                  "Super overs are excluded. In rain-shortened matches the phases are "
                  "approximate (see Data & methodology).", eyebrow="Analysis")
f = current_filters()
ORDER = {"phase": ["powerplay", "middle", "death"]}

tab_player, tab_board = st.tabs(["Player by phase", "Phase leaderboards"])

with tab_player:
    c1, c2, _ = st.columns([0.8, 1, 1.2])
    with c1:
        role_label = st.segmented_control("Role", ["Batting", "Bowling"], default="Batting",
                                          key="ph_role") or "Batting"
    role = "bat" if role_label == "Batting" else "bowl"
    with c2:
        pid = player_picker("Player", f, role, default="V Kohli" if role == "bat" else "JJ Bumrah",
                            key=f"ph_player_{role}")
    if pid is not None:
        if role == "bat":
            df = run("batting_by_phase", pid, f)
            charts = [("strike_rate", "Strike rate"), ("average", "Average"),
                      ("boundary_pct", "Boundary %"), ("dot_pct", "Dot ball %")]
            cols = {"phase": "Phase", "runs": "Runs", "balls": "Balls", "outs": "Outs",
                    "average": "Avg", "strike_rate": "SR", "fours": "4s", "sixes": "6s",
                    "dot_pct": "Dot %", "boundary_pct": "Boundary %"}
            share_col, share = "runs", "runs scored"
        else:
            df = run("bowling_by_phase", pid, f)
            charts = [("economy", "Economy"), ("wickets", "Wickets"),
                      ("strike_rate", "Balls per wicket"), ("dot_pct", "Dot ball %")]
            cols = {"phase": "Phase", "overs": "Overs", "runs": "Runs", "wickets": "Wkts",
                    "economy": "Econ", "average": "Avg", "strike_rate": "SR",
                    "dot_pct": "Dot %", "fours": "4s", "sixes": "6s"}
            share_col, share = "balls", "balls bowled"

        if df.empty:
            empty_note()
        else:
            grid = st.columns(4, gap="small")
            for col, (metric, title) in zip(grid, charts):
                with col:
                    chart(bar(df, "phase", metric, color="phase", color_map=PHASE_COLORS,
                              title=title, height=280, category_orders=ORDER),
                          key=f"ph_{role}_{metric}")
            c3, _ = st.columns([1, 1], gap="medium")
            with c3:
                chart(share_bars(df, "phase", share_col, title=f"Share of {share}",
                                 color_map=PHASE_COLORS, order=ORDER["phase"]),
                      key=f"ph_{role}_share")
                theme.chart_note(f"{int(df[share_col].sum()):,} {share}")
            theme.section("Numbers")
            table(df, cols)

with tab_board:
    c1, c2, c3 = st.columns(3)
    phase = c1.selectbox("Phase", ["powerplay", "middle", "death"], format_func=str.capitalize)
    role_label = c2.selectbox("Role", ["Batting", "Bowling"], key="ph_board_role")
    min_balls = c3.number_input("Minimum balls", 30, 3000, 180, step=30)
    role = "bat" if role_label == "Batting" else "bowl"
    board = run("phase_leaderboard", f, phase, role, int(min_balls)).head(25)
    if board.empty:
        empty_note("players")
    elif role == "bat":
        c4, c5 = st.columns([1, 1], gap="medium")
        with c4:
            hchart(hbar(board.head(15), "strike_rate", "name",
                        title=f"Highest strike rate in the {phase}", height=520),
                   key="ph_board_bat")
        with c5:
            table(board, {"name": "Player", "runs": "Runs", "balls": "Balls", "outs": "Outs",
                          "average": "Avg", "strike_rate": "SR", "boundaries": "4s+6s"},
                  height=520)
    else:
        c4, c5 = st.columns([1, 1], gap="medium")
        with c4:
            hchart(hbar(board.head(15), "economy", "name", fmt_spec=".2f",
                        title=f"Lowest economy in the {phase}", height=520),
                   key="ph_board_bowl")
        with c5:
            table(board, {"name": "Player", "overs": "Overs", "runs": "Runs", "wickets": "Wkts",
                          "economy": "Econ", "average": "Avg", "strike_rate": "SR"},
                  height=520)
