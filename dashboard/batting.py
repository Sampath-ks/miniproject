"""Feature 1 - Batting analysis."""

import plotly.express as px
import streamlit as st

from src.dashboard.common import (COMPETITION_COLORS, bar, chart, current_filters, empty_note,
                                  fmt, metric_row, player_picker, run, style_fig, table)

st.title("Batting analysis")
f = current_filters()

tab_player, tab_board = st.tabs(["Player profile", "Leaderboard"])

with tab_player:
    pid = player_picker("Batter", f, role="bat", default="V Kohli", key="bat_player")
    if pid is not None:
        summary = run("batting_summary", pid, f)
        if summary.empty or summary["innings"].fillna(0).sum() == 0:
            empty_note("batting innings")
        else:
            total = summary[summary["competition"] == "All"].iloc[0]
            metric_row([("Innings", int(total["innings"])), ("Runs", int(total["runs"])),
                        ("Average", fmt(total["average"])), ("Strike rate", fmt(total["strike_rate"])),
                        ("50s / 100s", f"{int(total['fifties'])} / {int(total['hundreds'])}"),
                        ("Highest", int(total["highest"]))])

            st.markdown("##### By competition")
            table(summary, {"competition": "Competition", "innings": "Inns", "runs": "Runs",
                            "balls": "Balls", "outs": "Outs", "average": "Avg",
                            "strike_rate": "SR", "highest": "HS", "fifties": "50s",
                            "hundreds": "100s", "fours": "4s", "sixes": "6s",
                            "dot_pct": "Dot %", "boundary_pct": "Boundary %"})

            by_comp = summary[summary["competition"] != "All"]
            c1, c2 = st.columns(2)
            with c1:
                chart(bar(by_comp, "competition", "runs", color="competition",
                          color_map=COMPETITION_COLORS, title="Runs by competition"))
            with c2:
                chart(bar(by_comp, "competition", "strike_rate", color="competition",
                          color_map=COMPETITION_COLORS, title="Strike rate by competition"))

            yearly = run("batting_by_year", pid, f)
            if len(yearly) > 1:
                st.markdown("##### Season by season")
                fig = px.bar(yearly, x="year", y="runs", title="Runs per year", text_auto=True)
                fig.update_traces(marker_color="#93C5FD", name="Runs")
                fig.add_scatter(x=yearly["year"], y=yearly["strike_rate"], name="Strike rate",
                                yaxis="y2", mode="lines+markers", line=dict(color="#1D4ED8"))
                fig.update_layout(yaxis2=dict(overlaying="y", side="right", title="SR",
                                              showgrid=False), yaxis_title="Runs")
                chart(style_fig(fig, 380))

            c3, c4 = st.columns(2)
            with c3:
                dis = run("dismissal_types", pid, f)
                if not dis.empty:
                    fig = px.pie(dis, names="dismissal_type", values="count", hole=0.55,
                                 title="How they get out")
                    chart(style_fig(fig, 340))
            with c4:
                inns = run("batting_innings", pid, f)
                if not inns.empty:
                    fig = px.histogram(inns, x="runs", nbins=20, title="Score distribution")
                    fig.update_traces(marker_color="#2563EB")
                    chart(style_fig(fig, 340))

            with st.expander("All innings"):
                inns = run("batting_innings", pid, f)
                table(inns.iloc[::-1], {"date": "Date", "competition": "Comp",
                                        "opponent": "Opponent", "position": "Pos",
                                        "runs": "Runs", "balls": "Balls", "fours": "4s",
                                        "sixes": "6s", "strike_rate": "SR",
                                        "dismissal": "Dismissal"}, height=400)

with tab_board:
    c1, c2 = st.columns([1, 1])
    min_balls = c1.number_input("Minimum balls faced", 0, 5000, 300, step=50)
    sort_by = c2.selectbox("Sort by", ["runs", "average", "strike_rate", "sixes", "hundreds"],
                           format_func=lambda s: s.replace("_", " ").title())
    board = run("batting_leaderboard", f, int(min_balls))
    if board.empty:
        empty_note("batters")
    else:
        board = board.sort_values(sort_by, ascending=False).head(50)
        table(board, {"name": "Player", "innings": "Inns", "runs": "Runs", "balls": "Balls",
                      "average": "Avg", "strike_rate": "SR", "highest": "HS", "fifties": "50s",
                      "hundreds": "100s", "fours": "4s", "sixes": "6s",
                      "boundary_pct": "Boundary %"}, height=460)
        top = board.head(40)
        fig = px.scatter(top, x="average", y="strike_rate", size="runs", hover_name="name",
                         title="Average vs strike rate (top 40, bubble = runs)")
        fig.update_traces(marker=dict(color="#2563EB", opacity=0.6))
        fig.update_layout(hovermode="closest")
        chart(style_fig(fig, 460))
