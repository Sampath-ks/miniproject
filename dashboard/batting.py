"""Feature 1 - Batting analysis.

Composition: the batter's runs as one giant figure, then where those runs
came from (boundaries against everything else) beside how the innings end,
the seasons as a switchable chart, and the score distribution. The
leaderboard is a broadcast ranking that re-sorts in place, with the same
batters on an average-against-strike-rate map."""

import pandas as pd
import streamlit as st

from src.dashboard import ui
from src.dashboard.blocks import (bars_from, fig, figures, identity_facts, masthead, name_lines,
                                  num, rank_rows)
from src.dashboard.common import (COMPETITION_LABELS, current_filters, empty_note, file_slug,
                                  player_name, player_picker, run, table)

f = current_filters()

tab_player, tab_board = st.tabs(["Player profile", "Leaderboard"])

with tab_player:
    with st.container(key="ctl_bat"):
        pid = player_picker("Batter", f, role="bat", default="V Kohli", key="bat_player")
    if pid is not None:
        summary = run("batting_summary", pid, f)
        if summary.empty or summary["innings"].fillna(0).sum() == 0:
            empty_note("batting innings")
        else:
            total = summary[summary["competition"] == "All"].iloc[0]
            who, facts = identity_facts(pid)
            masthead("bat_mh", name_lines(who["name"]), kicker="Batting", size="l", facts=facts,
                     lede=f"{int(total['innings'])} innings, {int(total['balls']):,} balls faced. "
                          "Every figure follows the filters.")
            figures("bat_figs", [
                fig("Runs", total["runs"], accent=True, note=f"{int(total['innings'])} innings"),
                fig("Average", total["average"], 2), fig("Strike rate", total["strike_rate"], 2),
                fig("50s", total["fifties"]), fig("100s", total["hundreds"]),
                fig("Highest", total["highest"])], lead=True)

            # where the runs came from | how the innings end
            c1, c2 = st.columns([1.3, 1], gap="large")
            with c1:
                runs = int(total["runs"])
                from_fours, from_sixes = 4 * int(total["fours"]), 6 * int(total["sixes"])
                ui.block("band", "bat_band", unit="runs", space="l",
                         head=dict(title=["Where the runs", "came from."],
                                   note=f"{int(total['fours']):,} fours and {int(total['sixes']):,} sixes. "
                                        f"Boundaries came off {num(total['boundary_pct']) or 0:.1f}% of balls."),
                         segs=[dict(label="Sixes", v=from_sixes, tone="accent"),
                               dict(label="Fours", v=from_fours, tone="ink"),
                               dict(label="Running between the wickets", v=max(runs - from_fours - from_sixes, 0), tone="muted")])
                by_comp = summary[summary["competition"] != "All"]
                if len(by_comp) > 1:
                    ui.block("share", "bat_comp", space="l",
                             head=dict(title=["By competition."],
                                       note="; ".join(f"{COMPETITION_LABELS.get(r.competition, r.competition)} strike rate "
                                                      f"{r.strike_rate:.1f} over {int(r.innings)} innings"
                                                      for r in by_comp.itertuples()) + "."),
                             rows=[dict(label=COMPETITION_LABELS.get(r.competition, r.competition), v=int(r.runs))
                                   for r in by_comp.sort_values("runs", ascending=False).itertuples()])
            with c2:
                dis = run("dismissal_types", pid, f)
                if not dis.empty:
                    ui.block("share", "bat_dismissals", space="l",
                             head=dict(title=["How the", "innings end."],
                                       note=f"{int(dis['count'].sum())} dismissals. Not-outs are not counted."),
                             rows=[dict(label=str(r.dismissal_type).capitalize(), v=int(r.count))
                                   for r in dis.sort_values("count", ascending=False).itertuples()])

            yearly = run("batting_by_year", pid, f)
            if len(yearly) > 1:
                best = int(yearly.loc[yearly["runs"].idxmax(), "year"])
                ui.block("bars", "bat_years", height=300, space="xl",
                         head=dict(title=["Season by season."], note="Hover a season for its innings and balls."),
                         sets=[dict(key="runs", label="Runs", digits=0, unit="runs", axis="year",
                                    bars=bars_from(yearly, "year", "runs", hl=[best],
                                                   tip=lambda r: f"{int(r.runs):,} runs in {int(r.innings)} innings"),
                                    foot=f"Best season {best}: {int(yearly['runs'].max()):,} runs."),
                               dict(key="sr", label="Strike rate", digits=1, unit="per 100 balls", axis="year",
                                    bars=bars_from(yearly, "year", "strike_rate",
                                                   tip=lambda r: f"strike rate {r.strike_rate:.1f} from {int(r.balls):,} balls"),
                                    ref=dict(v=num(total["strike_rate"]), label=f"Whole span {total['strike_rate']:.1f}")),
                               dict(key="avg", label="Average", digits=1, unit="runs per dismissal", axis="year",
                                    bars=bars_from(yearly, "year", "average",
                                                   tip=lambda r: f"average {r.average:.1f}, {int(r.outs)} dismissals"
                                                   if pd.notna(r.average) else "no dismissals"),
                                    foot="A season without a dismissal has no average.")])

            inns = run("batting_innings", pid, f)
            if not inns.empty:
                bins = (inns["runs"] // 10 * 10).astype(int).value_counts().sort_index()
                bins = bins.reindex(range(0, int(bins.index.max()) + 10, 10), fill_value=0)
                ui.block("bars", "bat_hist", height=240, space="xl",
                         head=dict(title=["Score distribution."], note=f"{len(inns)} innings in bins of 10 runs."),
                         sets=[dict(key="n", label="Innings", digits=0, unit="innings", axis="cat",
                                    labels=len(bins) <= 14,
                                    bars=[dict(x=int(lo), label=f"{lo}\u2013{lo + 9}", v=int(n),
                                               tip=f"{int(n)} innings of {lo}\u2013{lo + 9} runs") for lo, n in bins.items()])])

            with st.expander("By competition in numbers"):
                table(summary, {"competition": "Competition", "innings": "Inns", "runs": "Runs",
                                "balls": "Balls", "outs": "Outs", "average": "Avg",
                                "strike_rate": "SR", "highest": "HS", "fifties": "50s",
                                "hundreds": "100s", "fours": "4s", "sixes": "6s",
                                "dot_pct": "Dot %", "boundary_pct": "Boundary %"})
            with st.expander("Every innings"):
                table(inns.iloc[::-1], {"date": "Date", "competition": "Comp",
                                        "opponent": "Opponent", "position": "Pos",
                                        "runs": "Runs", "balls": "Balls", "fours": "4s",
                                        "sixes": "6s", "strike_rate": "SR",
                                        "dismissal": "Dismissal"}, height=420,
                      download=file_slug(player_name(pid), "batting-innings"))

with tab_board:
    with st.container(key="ctl_bat_board", horizontal=True):
        min_balls = st.number_input("Minimum balls faced", 0, 5000, 300, step=50, width=220)
    board = run("batting_leaderboard", f, int(min_balls))
    if board.empty:
        empty_note("batters")
    else:
        board = board.sort_values("runs", ascending=False)
        metrics = ["runs", "average", "strike_rate", "sixes", "hundreds", "innings", "boundary_pct"]
        ui.act(ui.block(
            "rank", "bat_rank", open=True, show=10, space="l",
            head=dict(title=["The run", "makers."], note=f"{len(board)} batters with {int(min_balls)} balls or more. "
                                                        "Pick a measure; a name opens the player."),
            rows=rank_rows(board, metrics),
            sorts=[dict(key="runs", label="Runs"), dict(key="average", label="Average", digits=2),
                   dict(key="strike_rate", label="Strike rate", digits=2), dict(key="sixes", label="Sixes"),
                   dict(key="hundreds", label="Hundreds")],
            facts=[dict(key="innings", label="inns"), dict(key="runs", label="runs"),
                   dict(key="strike_rate", label="SR", digits=1)]))
        ui.act(ui.block(
            "scatter", "bat_map", open=True, height=480, space="xl", medians=True,
            head=dict(title=["Average against", "strike rate."],
                      note="Every qualifying batter. Search to light up a name; the dashed lines are the medians."),
            points=[dict(id=int(r.player_id), name=r.name, sub=f"{int(r.runs):,} runs",
                         v=dict(average=num(r.average), strike_rate=num(r.strike_rate), runs=num(r.runs),
                                boundary_pct=num(r.boundary_pct)))
                    for r in board.itertuples()],
            axes=[dict(key="average", label="Average", digits=1), dict(key="strike_rate", label="Strike rate", digits=1),
                  dict(key="runs", label="Runs", digits=0), dict(key="boundary_pct", label="Boundary %", digits=1)],
            x="average", y="strike_rate", hl=[int(i) for i in board.head(5)["player_id"]]))
        with st.expander("The leaderboard as a table"):
            table(board, {"name": "Player", "innings": "Inns", "runs": "Runs", "balls": "Balls",
                          "average": "Avg", "strike_rate": "SR", "highest": "HS", "fifties": "50s",
                          "hundreds": "100s", "fours": "4s", "sixes": "6s",
                          "boundary_pct": "Boundary %"}, height=460,
                  download=file_slug("batting-leaderboard", f"min{int(min_balls)}"))
