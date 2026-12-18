"""Feature 2 - Bowling analysis.

Composition: the wicket count as the headline, then the bowler's three
phases as a strip of economy figures (where they are used and what it
costs), what the batters got off every ball, how the wickets come and the
best spells. The leaderboard re-sorts in place; lower-is-better measures
rank from the cheapest."""

import streamlit as st

from src.dashboard import ui
from src.dashboard.blocks import (bars_from, fig, figures, identity_facts, masthead, name_lines,
                                  num, rank_rows)
from src.dashboard.common import (COMPETITION_LABELS, PHASE_LABELS, PHASE_ORDER, current_filters,
                                  empty_note, file_slug, player_name, player_picker, run, table)

f = current_filters()

tab_player, tab_board = st.tabs(["Player profile", "Leaderboard"])

with tab_player:
    with st.container(key="ctl_bowl"):
        pid = player_picker("Bowler", f, role="bowl", default="JJ Bumrah", key="bowl_player")
    if pid is not None:
        summary = run("bowling_summary", pid, f)
        if summary.empty or summary["balls"].fillna(0).sum() == 0:
            empty_note("bowling innings")
        else:
            total = summary[summary["competition"] == "All"].iloc[0]
            who, facts = identity_facts(pid)
            masthead("bowl_mh", name_lines(who["name"]), kicker="Bowling", size="l", facts=facts,
                     lede=f"{int(total['innings'])} innings, {total['overs']} overs. "
                          "Every figure follows the filters.")
            figures("bowl_figs", [
                fig("Wickets", total["wickets"], accent=True, note=f"{int(total['innings'])} innings"),
                fig("Economy", total["economy"], 2, unit="per over"),
                fig("Average", total["average"], 2, unit="runs per wicket"),
                fig("Strike rate", total["strike_rate"], 2, unit="balls per wicket"),
                fig("4-wicket hauls", total["four_wkt_hauls"]), fig("Maidens", total["maidens"])], lead=True)

            phases = run("bowling_by_phase", pid, f)
            if not phases.empty:
                ph = phases.set_index("phase").reindex([p for p in PHASE_ORDER if p in set(phases["phase"])])
                figures("bowl_phase", [
                    fig(PHASE_LABELS[p], r["economy"], 2, unit="per over",
                        note=f"{int(r['balls']):,} balls, {r['dot_pct']:.1f}% dots, {int(r['wickets'])} wickets")
                    for p, r in ph.iterrows()], count=True, space="xl",
                    head=dict(title=["Where the overs go,", "what they cost."],
                              note="Economy in each phase of the innings. Wickets by phase across all bowlers are on the Match phases page."))

            c1, c2 = st.columns([1.3, 1], gap="large")
            with c1:
                balls, dots = int(total["balls"]), int(total["dots"])
                fours, sixes = int(total["fours"]), int(total["sixes"])
                ui.block("band", "bowl_band", unit="balls", space="l",
                         head=dict(title=["What the batters", "got."],
                                   note=f"Every one of {balls:,} balls. Wides and no-balls are extras: "
                                        f"{int(total['wides'])} wides, {int(total['noballs'])} no-balls."),
                         segs=[dict(label="Dot balls", v=dots, tone="accent"),
                               dict(label="Singles, twos and threes", v=max(balls - dots - fours - sixes, 0), tone="soft"),
                               dict(label="Fours", v=fours, tone="ink"),
                               dict(label="Sixes", v=sixes, tone="muted")])
            with c2:
                wk = run("wickets_by_type", pid, f)
                if not wk.empty:
                    ui.block("share", "bowl_wkts", space="l",
                             head=dict(title=["How the", "wickets come."],
                                       note=f"{int(wk['count'].sum())} wickets. Run outs are not credited to the bowler."),
                             rows=[dict(label=str(r.wicket_type).capitalize(), v=int(r.count))
                                   for r in wk.sort_values("count", ascending=False).itertuples()])

            best = run("best_bowling", pid, f, 10)
            if not best.empty:
                best["figures"] = best["wickets"].astype(str) + "/" + best["runs"].astype(str)
                figures("bowl_best", [
                    fig(f"{r.date[:4]} v {r.opponent}", None, text=r.figures,
                        note=f"{COMPETITION_LABELS.get(r.competition, r.competition)}, {int(r.balls)} balls",
                        accent=i == 0)
                    for i, r in enumerate(best.head(4).itertuples())], count=False, space="xl",
                    head=dict(title=["Best figures."], note="Wickets / runs conceded. The full ten are in the table below."))

            yearly = run("bowling_by_year", pid, f)
            if len(yearly) > 1:
                top = int(yearly.loc[yearly["wickets"].idxmax(), "year"])
                ui.block("bars", "bowl_years", height=300, space="xl",
                         head=dict(title=["Season by season."], note="Hover a season for its overs."),
                         sets=[dict(key="wkts", label="Wickets", digits=0, unit="wickets", axis="year",
                                    bars=bars_from(yearly, "year", "wickets", hl=[top],
                                                   tip=lambda r: f"{int(r.wickets)} wickets in {r.overs} overs"),
                                    foot=f"Best season {top}: {int(yearly['wickets'].max())} wickets."),
                               dict(key="econ", label="Economy", digits=2, unit="per over", axis="year",
                                    bars=bars_from(yearly, "year", "economy",
                                                   tip=lambda r: f"economy {r.economy:.2f} over {r.overs} overs"),
                                    ref=dict(v=num(total["economy"]), label=f"Whole span {total['economy']:.2f}"),
                                    foot="Lower is better."),
                               dict(key="dots", label="Dot %", digits=1, unit="% of balls", axis="year",
                                    bars=bars_from(yearly, "year", "dot_pct",
                                                   tip=lambda r: f"{r.dot_pct:.1f}% dots from {int(r.balls):,} balls"))])

            with st.expander("Best figures and competitions in numbers"):
                if not best.empty:
                    table(best, {"date": "Date", "competition": "Comp", "opponent": "Opponent",
                                 "figures": "Figures", "balls": "Balls", "economy": "Econ"}, height=330)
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
    with st.container(key="ctl_bowl_board", horizontal=True):
        min_balls = st.number_input("Minimum balls bowled", 0, 5000, 300, step=60, width=220)
    board = run("bowling_leaderboard", f, int(min_balls))
    if board.empty:
        empty_note("bowlers")
    else:
        board = board.sort_values("wickets", ascending=False)
        metrics = ["wickets", "economy", "average", "strike_rate", "dot_pct", "innings", "overs"]
        ui.act(ui.block(
            "rank", "bowl_rank", open=True, show=10, space="l",
            head=dict(title=["The wicket", "takers."], note=f"{len(board)} bowlers with {int(min_balls)} balls or more. "
                                                            "Pick a measure; a name opens the player."),
            rows=rank_rows(board, metrics),
            sorts=[dict(key="wickets", label="Wickets"), dict(key="economy", label="Economy", digits=2, asc=True),
                   dict(key="average", label="Average", digits=2, asc=True),
                   dict(key="strike_rate", label="Strike rate", digits=2, asc=True),
                   dict(key="dot_pct", label="Dot %", digits=1)],
            facts=[dict(key="innings", label="inns"), dict(key="wickets", label="wkts"),
                   dict(key="economy", label="econ", digits=2)]))
        ui.act(ui.block(
            "scatter", "bowl_map", open=True, height=480, space="xl", medians=True,
            head=dict(title=["Economy against", "strike rate."],
                      note="Lower-left is better on both: cheap and frequent. Dashed lines are the medians."),
            points=[dict(id=int(r.player_id), name=r.name, sub=f"{int(r.wickets)} wickets",
                         v=dict(economy=num(r.economy), strike_rate=num(r.strike_rate), wickets=num(r.wickets),
                                dot_pct=num(r.dot_pct), average=num(r.average)))
                    for r in board.itertuples()],
            axes=[dict(key="economy", label="Economy", digits=2, lower=True),
                  dict(key="strike_rate", label="Strike rate", digits=1, lower=True),
                  dict(key="average", label="Average", digits=1, lower=True),
                  dict(key="wickets", label="Wickets", digits=0), dict(key="dot_pct", label="Dot %", digits=1)],
            x="economy", y="strike_rate", hl=[int(i) for i in board.head(5)["player_id"]]))
        with st.expander("The leaderboard as a table"):
            table(board, {"name": "Player", "innings": "Inns", "overs": "Overs", "wickets": "Wkts",
                          "economy": "Econ", "average": "Avg", "strike_rate": "SR",
                          "dot_pct": "Dot %", "four_wkt_hauls": "4w+", "maidens": "Maidens"},
                  height=460, download=file_slug("bowling-leaderboard", f"min{int(min_balls)}"))
