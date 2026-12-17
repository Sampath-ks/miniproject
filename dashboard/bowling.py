"""Feature 2 - Bowling analysis."""

import streamlit as st

from src.dashboard import theme
from src.dashboard.common import (COMPETITION_COLORS, PHASE_COLORS, bar, chart,
                                  current_filters, empty_note, file_slug, fmt, line, metric_row,
                                  phase_axis, player_name, player_picker, run, scatter,
                                  share_bars, show_identity, table)

theme.page_header("Bowling", "Wickets, economy and control, split by competition and season.",
                  eyebrow="Analysis")
f = current_filters()

tab_player, tab_board = st.tabs(["Player profile", "Leaderboard"])

with tab_player:
    c_pick, _ = st.columns([1, 2])
    with c_pick:
        pid = player_picker("Bowler", f, role="bowl", default="JJ Bumrah", key="bowl_player")
    if pid is not None:
        summary = run("bowling_summary", pid, f)
        if summary.empty or summary["balls"].fillna(0).sum() == 0:
            empty_note("bowling innings")
        else:
            total = summary[summary["competition"] == "All"].iloc[0]
            show_identity(pid)
            metric_row([("Wickets", int(total["wickets"]), f"{int(total['innings'])} innings"),
                        ("Economy", fmt(total["economy"])),
                        ("Average", fmt(total["average"])),
                        ("Strike rate", fmt(total["strike_rate"]), "balls per wicket"),
                        ("Overs", total["overs"])])

            by_comp = summary[summary["competition"] != "All"]
            c1, c2 = st.columns(2, gap="medium")
            with c1:
                chart(bar(by_comp, "competition", "wickets", color="competition",
                          color_map=COMPETITION_COLORS, title="Wickets by competition"),
                      key="bowl_comp_wkts")
            with c2:
                chart(bar(by_comp, "competition", "economy", color="competition",
                          color_map=COMPETITION_COLORS, title="Economy by competition"),
                      key="bowl_comp_econ")
            theme.chart_note(" · ".join(f"{r.competition}: {int(r.innings)} innings"
                                        for r in by_comp.itertuples()),
                             caveat="economy = runs conceded per over")

            yearly = run("bowling_by_year", pid, f)
            if len(yearly) > 1:
                theme.section("Season by season")
                c3, c4 = st.columns(2, gap="medium")
                with c3:
                    chart(bar(yearly, "year", "wickets", title="Wickets per year", labels=False),
                          key="bowl_year_wkts")
                with c4:
                    chart(line(yearly, "year", "economy", title="Economy per year",
                               y_fmt=".2f"), key="bowl_year_econ")

            phases = run("bowling_by_phase", pid, f)
            if not phases.empty:
                # where a bowler is used, and what it costs: the analysis that matters
                # most for bowlers and has no batting equivalent on this page
                theme.section("By phase", "powerplay, middle overs and death")
                p1, p2 = st.columns(2, gap="medium")
                for col, metric, title, spec in ((p1, "economy", "Economy by phase", ".2f"),
                                                 (p2, "dot_pct", "Dot ball % by phase", ".1f")):
                    with col:
                        fig = bar(phases, "phase", metric, color="phase", color_map=PHASE_COLORS,
                                  title=title, height=280, fmt_spec=spec)
                        phase_axis(fig)
                        chart(fig, key=f"bowl_phase_{metric}")
                theme.chart_note(" \u00b7 ".join(f"{r.phase}: {int(r.balls):,} balls"
                                                 for r in phases.itertuples()),
                                 caveat="wickets by phase are on the Match phases page")

            theme.section("Wickets and best figures")
            c5, c6 = st.columns(2, gap="medium")
            with c5:
                wk = run("wickets_by_type", pid, f)
                if not wk.empty:
                    chart(share_bars(wk, "wicket_type", "count",
                                     title="How the wickets come"), key="bowl_wkt_types")
                    theme.chart_note(f"{int(wk['count'].sum())} wickets",
                                     caveat="run outs are not credited to the bowler")
            with c6:
                best = run("best_bowling", pid, f, 10)
                best["figures"] = best["wickets"].astype(str) + "/" + best["runs"].astype(str)
                st.markdown("**Best figures**")
                table(best, {"date": "Date", "competition": "Comp", "opponent": "Opponent",
                             "figures": "Figures", "balls": "Balls", "economy": "Econ"},
                      height=330)

            theme.section("By competition")
            table(summary, {"competition": "Competition", "innings": "Inns", "overs": "Overs",
                            "runs": "Runs", "wickets": "Wkts", "economy": "Econ",
                            "average": "Avg", "strike_rate": "SR", "maidens": "Maidens",
                            "four_wkt_hauls": "4w+", "dot_pct": "Dot %", "wides": "Wides",
                            "noballs": "No-balls"})
            with st.expander("Every innings"):
                table(run("bowling_innings", pid, f).iloc[::-1],
                      {"date": "Date", "competition": "Comp", "opponent": "Opponent",
                       "balls": "Balls", "runs": "Runs", "wickets": "Wkts", "economy": "Econ"},
                      height=420, download=file_slug(player_name(pid), "bowling-innings"))

with tab_board:
    c1, c2, _ = st.columns([1, 1, 1])
    min_balls = c1.number_input("Minimum balls bowled", 0, 5000, 300, step=60)
    sort_by = c2.selectbox("Sort by", ["wickets", "economy", "average", "strike_rate", "dot_pct"],
                           format_func=lambda s: s.replace("_pct", " %").replace("_", " ").capitalize())
    board = run("bowling_leaderboard", f, int(min_balls))
    if board.empty:
        empty_note("bowlers")
    else:
        ascending = sort_by in ("economy", "average", "strike_rate")
        board = board.sort_values(sort_by, ascending=ascending).head(50)
        chart(scatter(board.head(40), "economy", "strike_rate", "wickets", "name",
                      title="Economy against strike rate, top 40 (lower-left is better)",
                      x_title="Economy (runs per over)", y_title="Balls per wicket"),
              key="bowl_board_scatter")
        table(board, {"name": "Player", "innings": "Inns", "overs": "Overs", "wickets": "Wkts",
                      "economy": "Econ", "average": "Avg", "strike_rate": "SR",
                      "dot_pct": "Dot %", "four_wkt_hauls": "4w+", "maidens": "Maidens"},
              height=460, download=file_slug("bowling-leaderboard", f"min{int(min_balls)}"))
