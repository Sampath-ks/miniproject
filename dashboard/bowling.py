"""Feature 2 - Bowling analysis."""

import plotly.express as px
import streamlit as st

from src.dashboard.common import (COMPETITION_COLORS, bar, chart, current_filters, empty_note,
                                  fmt, metric_row, player_picker, run, style_fig, table)

st.title("Bowling analysis")
f = current_filters()

tab_player, tab_board = st.tabs(["Player profile", "Leaderboard"])

with tab_player:
    pid = player_picker("Bowler", f, role="bowl", default="JJ Bumrah", key="bowl_player")
    if pid is not None:
        summary = run("bowling_summary", pid, f)
        if summary.empty or summary["balls"].fillna(0).sum() == 0:
            empty_note("bowling innings")
        else:
            total = summary[summary["competition"] == "All"].iloc[0]
            metric_row([("Innings", int(total["innings"])), ("Overs", total["overs"]),
                        ("Wickets", int(total["wickets"])), ("Economy", fmt(total["economy"])),
                        ("Average", fmt(total["average"])),
                        ("Strike rate", fmt(total["strike_rate"]))])

            st.markdown("##### By competition")
            table(summary, {"competition": "Competition", "innings": "Inns", "overs": "Overs",
                            "runs": "Runs", "wickets": "Wkts", "economy": "Econ",
                            "average": "Avg", "strike_rate": "SR", "maidens": "Maidens",
                            "four_wkt_hauls": "4w+", "dot_pct": "Dot %", "wides": "Wides",
                            "noballs": "No-balls"})

            by_comp = summary[summary["competition"] != "All"]
            c1, c2 = st.columns(2)
            with c1:
                chart(bar(by_comp, "competition", "wickets", color="competition",
                          color_map=COMPETITION_COLORS, title="Wickets by competition"))
            with c2:
                chart(bar(by_comp, "competition", "economy", color="competition",
                          color_map=COMPETITION_COLORS, title="Economy by competition"))

            yearly = run("bowling_by_year", pid, f)
            if len(yearly) > 1:
                st.markdown("##### Season by season")
                fig = px.bar(yearly, x="year", y="wickets", title="Wickets per year",
                             text_auto=True)
                fig.update_traces(marker_color="#A7F3D0", name="Wickets")
                fig.add_scatter(x=yearly["year"], y=yearly["economy"], name="Economy",
                                yaxis="y2", mode="lines+markers", line=dict(color="#047857"))
                fig.update_layout(yaxis2=dict(overlaying="y", side="right", title="Economy",
                                              showgrid=False), yaxis_title="Wickets")
                chart(style_fig(fig, 380))

            c3, c4 = st.columns(2)
            with c3:
                wk = run("wickets_by_type", pid, f)
                if not wk.empty:
                    fig = px.pie(wk, names="wicket_type", values="count", hole=0.55,
                                 title="How the wickets come")
                    chart(style_fig(fig, 340))
            with c4:
                st.markdown("**Best figures**")
                best = run("best_bowling", pid, f, 10)
                best["figures"] = best["wickets"].astype(str) + "/" + best["runs"].astype(str)
                table(best, {"date": "Date", "competition": "Comp", "opponent": "Opponent",
                             "figures": "Figures", "balls": "Balls", "economy": "Econ"})

with tab_board:
    c1, c2 = st.columns(2)
    min_balls = c1.number_input("Minimum balls bowled", 0, 5000, 300, step=60)
    sort_by = c2.selectbox("Sort by", ["wickets", "economy", "average", "strike_rate", "dot_pct"],
                           format_func=lambda s: s.replace("_", " ").replace("pct", "%").title())
    board = run("bowling_leaderboard", f, int(min_balls))
    if board.empty:
        empty_note("bowlers")
    else:
        ascending = sort_by in ("economy", "average", "strike_rate")
        board = board.sort_values(sort_by, ascending=ascending).head(50)
        table(board, {"name": "Player", "innings": "Inns", "overs": "Overs", "wickets": "Wkts",
                      "economy": "Econ", "average": "Avg", "strike_rate": "SR",
                      "dot_pct": "Dot %", "four_wkt_hauls": "4w+", "maidens": "Maidens"},
              height=460)
        top = board.head(40)
        fig = px.scatter(top, x="economy", y="strike_rate", size="wickets", hover_name="name",
                         title="Economy vs strike rate (top 40, bubble = wickets; lower-left is better)")
        fig.update_traces(marker=dict(color="#059669", opacity=0.6))
        fig.update_layout(hovermode="closest")
        chart(style_fig(fig, 460))
