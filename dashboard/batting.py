"""Feature 1 - Batting analysis."""

import plotly.express as px
import streamlit as st

from src.dashboard import theme
from src.dashboard.common import (COMPETITION_COLORS, bar, chart, current_filters,
                                  empty_note, file_slug, fmt, line, metric_row, player_name,
                                  player_picker, run, scatter, share_bars, show_identity,
                                  style_fig, table)

theme.page_header("Batting", "Runs, tempo and consistency, split by competition and season.",
                  eyebrow="Analysis")
f = current_filters()

tab_player, tab_board = st.tabs(["Player profile", "Leaderboard"])

with tab_player:
    c_pick, _ = st.columns([1, 2])
    with c_pick:
        pid = player_picker("Batter", f, role="bat", default="V Kohli", key="bat_player")
    if pid is not None:
        summary = run("batting_summary", pid, f)
        if summary.empty or summary["innings"].fillna(0).sum() == 0:
            empty_note("batting innings")
        else:
            total = summary[summary["competition"] == "All"].iloc[0]
            show_identity(pid)
            metric_row([("Runs", int(total["runs"]), f"{int(total['innings'])} innings"),
                        ("Average", fmt(total["average"])),
                        ("Strike rate", fmt(total["strike_rate"])),
                        ("50s / 100s", f"{int(total['fifties'])} / {int(total['hundreds'])}"),
                        ("Highest", int(total["highest"]))])

            by_comp = summary[summary["competition"] != "All"]
            c1, c2 = st.columns(2, gap="medium")
            with c1:
                chart(bar(by_comp, "competition", "runs", color="competition",
                          color_map=COMPETITION_COLORS, title="Runs by competition"),
                      key="bat_comp_runs")
            with c2:
                chart(bar(by_comp, "competition", "strike_rate", color="competition",
                          color_map=COMPETITION_COLORS, title="Strike rate by competition"),
                      key="bat_comp_sr")
            theme.chart_note(" · ".join(f"{r.competition}: {int(r.innings)} innings"
                                        for r in by_comp.itertuples()),
                             caveat="strike rate = runs per 100 balls")

            yearly = run("batting_by_year", pid, f)
            if len(yearly) > 1:
                theme.section("Season by season")
                c3, c4 = st.columns(2, gap="medium")
                with c3:
                    chart(bar(yearly, "year", "runs", title="Runs per year", labels=False),
                          key="bat_year_runs")
                with c4:
                    chart(line(yearly, "year", "strike_rate", title="Strike rate per year"),
                          key="bat_year_sr")

            theme.section("Dismissals and scores")
            c5, c6 = st.columns(2, gap="medium")
            with c5:
                dis = run("dismissal_types", pid, f)
                if not dis.empty:
                    chart(share_bars(dis, "dismissal_type", "count",
                                     title="How the innings end"), key="bat_dismissals")
                    theme.chart_note(f"{int(dis['count'].sum())} dismissals",
                                     caveat="not-outs are not counted")
            with c6:
                inns = run("batting_innings", pid, f)
                if not inns.empty:
                    fig = px.histogram(inns, x="runs", title="Score distribution")
                    fig.update_traces(xbins=dict(start=0, size=10))
                    fig.update_traces(marker_color=theme.SERIES[0], marker_line_width=0,
                                      hovertemplate="%{x} runs<br><b>%{y} innings</b><extra></extra>")
                    fig.update_xaxes(title="Runs in the innings")
                    fig.update_yaxes(title="Innings")
                    chart(style_fig(fig, 330, legend=False), key="bat_hist")
                    theme.chart_note(f"{len(inns)} innings", caveat="bins of 10 runs")

            theme.section("By competition")
            table(summary, {"competition": "Competition", "innings": "Inns", "runs": "Runs",
                            "balls": "Balls", "outs": "Outs", "average": "Avg",
                            "strike_rate": "SR", "highest": "HS", "fifties": "50s",
                            "hundreds": "100s", "fours": "4s", "sixes": "6s",
                            "dot_pct": "Dot %", "boundary_pct": "Boundary %"})

            with st.expander("Every innings"):
                inns = run("batting_innings", pid, f)
                table(inns.iloc[::-1], {"date": "Date", "competition": "Comp",
                                        "opponent": "Opponent", "position": "Pos",
                                        "runs": "Runs", "balls": "Balls", "fours": "4s",
                                        "sixes": "6s", "strike_rate": "SR",
                                        "dismissal": "Dismissal"}, height=420,
                      download=file_slug(player_name(pid), "batting-innings"))

with tab_board:
    c1, c2, _ = st.columns([1, 1, 1])
    min_balls = c1.number_input("Minimum balls faced", 0, 5000, 300, step=50)
    sort_by = c2.selectbox("Sort by", ["runs", "average", "strike_rate", "sixes", "hundreds"],
                           format_func=lambda s: s.replace("_", " ").capitalize())
    board = run("batting_leaderboard", f, int(min_balls))
    if board.empty:
        empty_note("batters")
    else:
        board = board.sort_values(sort_by, ascending=False).head(50)
        chart(scatter(board.head(40), "average", "strike_rate", "runs", "name",
                      title="Average against strike rate, top 40 (bubble size = runs)",
                      x_title="Batting average", y_title="Strike rate"), key="bat_board_scatter")
        table(board, {"name": "Player", "innings": "Inns", "runs": "Runs", "balls": "Balls",
                      "average": "Avg", "strike_rate": "SR", "highest": "HS", "fifties": "50s",
                      "hundreds": "100s", "fours": "4s", "sixes": "6s",
                      "boundary_pct": "Boundary %"}, height=460,
              download=file_slug("batting-leaderboard", f"min{int(min_balls)}"))
