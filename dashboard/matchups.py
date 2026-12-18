"""Feature 4 - Batter vs bowler.

Composition: a versus card (batter left in the accent, bowler right, a large
outlined VS between them), the verdict as one large sentence, the contest in
figures and every ball of it as one band. Each player's match-ups are a
ranking that re-sorts in place, and the grid is a diverging heat map."""

import streamlit as st

from src.analytics import grids
from src.analytics.queries import Filters
from src.dashboard import ui
from src.dashboard.blocks import fig, figures, heat_rows, name_lines, num
from src.dashboard.common import (COMPETITION_LABELS, current_filters, empty_note, file_slug,
                                  player_name, player_picker, run, table)

f = current_filters()
# opponents are often overseas players, so pickers here ignore "Indian players only"
f_all = Filters(f.competitions, f.year_from, f.year_to, indian_only=False)

tab_h2h, tab_bat, tab_bowl, tab_grid = st.tabs(["Head to head", "A batter's match-ups",
                                                "A bowler's match-ups", "Match-up grid"])

with tab_h2h:
    with st.container(key="ctl_mu"):
        c1, c2, _ = st.columns([1, 1, 1])
        with c1:
            batter = player_picker("Batter", f_all, "bat", default="V Kohli", key="mu_batter")
        with c2:
            bowler = player_picker("Bowler", f_all, "bowl", default="SP Narine", key="mu_bowler")
    if batter is not None and bowler is not None:
        h2h = run("head_to_head", batter, bowler, f)
        bat_n, bowl_n = player_name(batter), player_name(bowler)
        ui.act(ui.block("versus", "mu_vs", mode="clash", open=True, space="s", rows=[],
                        a=dict(name=name_lines(bat_n), id=int(batter), role="Batter"),
                        b=dict(name=name_lines(bowl_n), id=int(bowler), role="Bowler")))
        if h2h.empty:
            empty_note(f"deliveries between {bat_n} and {bowl_n}")
        else:
            t = h2h[h2h["competition"] == "All"].iloc[0]
            sr, outs, balls = t["strike_rate"], int(t["dismissals"]), int(t["balls"])
            if balls < 30:
                parts = [dict(t="Small sample: only "), dict(b=f"{balls} balls"), dict(t=". Read with caution.")]
            elif outs and balls / outs < 18:
                parts = [dict(b=bowl_n), dict(t=" has the upper hand: a dismissal every "),
                         dict(b=f"{balls / outs:.0f} balls"), dict(t=".")]
            elif sr >= 140:
                parts = [dict(b=bat_n), dict(t=" dominates, scoring at "), dict(b=f"{sr:.0f}"),
                         dict(t=" per 100 balls.")]
            elif sr < 110:
                parts = [dict(b=bowl_n), dict(t=f" has the upper hand, holding {bat_n} to a strike rate of "),
                         dict(b=f"{sr:.0f}"), dict(t=".")]
            else:
                parts = [dict(t="An even contest.")]
            ui.block("statement", "mu_verdict", parts=parts, space="s")
            figures("mu_figs", [
                fig("Balls", balls), fig("Runs", t["runs"]), fig("Dismissals", outs, accent=outs > 0),
                fig("Strike rate", sr, 2), fig("Average", t["average"], 2),
                fig("Dot ball %", t["dot_pct"], 1)], count=True, space="l")
            dots, fours, sixes = int(t["dots"]), int(t["fours"]), int(t["sixes"])
            ui.block("band", "mu_band", unit="balls", space="l",
                     head=dict(title=["Every ball", "of the contest."],
                               note="Balls exclude wides. Dismissals count only wickets credited to the bowler (not run outs)."),
                     segs=[dict(label="Dot balls", v=dots, tone="soft"),
                           dict(label="Singles, twos and threes", v=max(balls - dots - fours - sixes, 0), tone="muted"),
                           dict(label="Fours", v=fours, tone="ink"), dict(label="Sixes", v=sixes, tone="accent")])
            with st.expander("By competition"):
                table(h2h.assign(competition=h2h["competition"].map(lambda c: COMPETITION_LABELS.get(c, c))),
                      {"competition": "Competition", "matches": "Matches", "balls": "Balls",
                       "runs": "Runs", "dismissals": "Outs", "strike_rate": "SR",
                       "average": "Avg", "dots": "Dots", "fours": "4s", "sixes": "6s",
                       "dot_pct": "Dot %"})


def matchup_tab(role: str, label: str, default: str, key: str) -> None:
    with st.container(key=f"ctl_{key}"):
        c1, c2, _ = st.columns([1, 1, 1], vertical_alignment="bottom")
        with c1:
            pid = player_picker(label, f_all, role, default=default, key=key)
        if pid is None:
            return
        with c2:
            min_balls = st.slider("Minimum balls in the match-up", 6, 60, 18, key=f"{key}_min")
    df = run("matchups", pid, f, role, min_balls)
    if df.empty:
        empty_note("match-ups")
        return
    who = "bowlers" if role == "bat" else "batters"
    name = player_name(pid)
    if role == "bat":
        best = df.sort_values("strike_rate", ascending=False).head(10)
        worst = df.sort_values(["dismissals", "strike_rate"], ascending=[False, True]).head(10)
        best_t, worst_t = "Scores freely against", "Dismissed most often by"
        sorts = [dict(key="strike_rate", label="Scores fastest", digits=1),
                 dict(key="dismissals", label="Out most often"),
                 dict(key="strike_rate_low", label="Held quietest", digits=1, asc=True, unit="strike rate"),
                 dict(key="balls", label="Faced most")]
    else:
        best = df.sort_values(["dismissals", "strike_rate"], ascending=[False, True]).head(10)
        worst = df.sort_values("strike_rate", ascending=False).head(10)
        best_t, worst_t = "Dismisses most often", "Scored against most freely by"
        sorts = [dict(key="dismissals", label="Dismissed most"),
                 dict(key="strike_rate_low", label="Kept quietest", digits=1, asc=True, unit="strike rate"),
                 dict(key="strike_rate", label="Scored off most", digits=1),
                 dict(key="balls", label="Bowled to most")]
    rows = [dict(id=int(r.player_id), name=r.opponent,
                 m=dict(strike_rate=num(r.strike_rate), strike_rate_low=num(r.strike_rate),
                        dismissals=num(r.dismissals), balls=num(r.balls), runs=num(r.runs)))
            for r in df.itertuples()]
    ui.act(ui.block("rank", f"{key}_rank", open=True, show=10, space="l", rows=rows, sorts=sorts,
                    facts=[dict(key="balls", label="balls"), dict(key="runs", label="runs"),
                           dict(key="dismissals", label="out")],
                    head=dict(title=[f"{name} against", f"{len(df)} {who}."],
                              note=f"At least {min_balls} balls each. A name opens that player.")))
    ui.act(ui.block(
        "scatter", f"{key}_map", open=True, height=440, space="xl", medians=True,
        head=dict(title=["How long, how fast."], note=f"Every {who[:-1]}: balls in the match-up against the strike rate."),
        points=[dict(id=int(r.player_id), name=r.opponent, sub=f"{int(r.dismissals)} out",
                     v=dict(balls=num(r.balls), strike_rate=num(r.strike_rate), dismissals=num(r.dismissals),
                            average=num(r.average))) for r in df.itertuples()],
        axes=[dict(key="balls", label="Balls", digits=0), dict(key="strike_rate", label="Strike rate", digits=1),
              dict(key="dismissals", label="Dismissals", digits=0), dict(key="average", label="Average", digits=1)],
        x="balls", y="strike_rate"))
    cols = {"opponent": "Opponent", "balls": "Balls", "runs": "Runs", "dismissals": "Outs",
            "strike_rate": "SR", "average": "Avg"}
    with st.expander(f"{best_t} / {worst_t}"):
        c3, c4 = st.columns(2, gap="medium")
        with c3:
            st.markdown(f"**{best_t}**")
            table(best, cols)
        with c4:
            st.markdown(f"**{worst_t}**")
            table(worst, cols)
    with st.expander(f"All {len(df)} {who}"):
        table(df, cols, height=420, download=file_slug(name, "matchups"))


with tab_bat:
    matchup_tab("bat", "Batter", "V Kohli", "mu_tab_batter")
with tab_bowl:
    matchup_tab("bowl", "Bowler", "JJ Bumrah", "mu_tab_bowler")


def _grid_pick(bats, bowls):
    """Batter and bowler choices (most runs / wickets first) and the cell minimum."""
    with st.container(key="ctl_grid"):
        c1, c2, c3 = st.columns([1.2, 1.2, 0.8])
        chosen_bat = c1.multiselect("Batters", list(bats), default=list(bats)[:8],
                                    max_selections=12, key="grid_bats",
                                    help="Most runs first. Up to 12.")
        chosen_bowl = c2.multiselect("Bowlers", list(bowls), default=list(bowls)[:8],
                                     max_selections=12, key="grid_bowls",
                                     help="Most wickets first. Up to 12.")
        min_balls = c3.slider("Minimum balls in a cell", 6, 60, 18, key="grid_min")
    return chosen_bat, chosen_bowl, min_balls


def grid_tab() -> None:
    """Chosen batters x chosen bowlers, coloured by strike rate against the
    grid's pooled strike rate; cells under the minimum stay empty."""
    bat_board, bowl_board = run("batting_leaderboard", f, 300), run("bowling_leaderboard", f, 300)
    if bat_board.empty or bowl_board.empty:
        empty_note("players")
        return
    bats = dict(zip(bat_board["name"], bat_board["player_id"].astype(int)))
    bowls = dict(zip(bowl_board["name"], bowl_board["player_id"].astype(int)))
    chosen_bat, chosen_bowl, min_balls = _grid_pick(bats, bowls)
    if not chosen_bat or not chosen_bowl:
        empty_note("players selected")
        return
    m = run("matchup_matrix", f, tuple(bats[n] for n in chosen_bat),
            tuple(bowls[n] for n in chosen_bowl))
    m = m.assign(batter=m["batter_id"].map({v: k for k, v in bats.items()}),
                 bowler=m["bowler_id"].map({v: k for k, v in bowls.items()}))
    g = grids.matchup_grid(m, chosen_bat, chosen_bowl, min_balls)
    if not g.cells:
        empty_note(f"pairs with {min_balls}+ balls among these players")
        return
    ui.block("heat", "grid_heat", cols=list(g.z.columns), rows=heat_rows(g), space="l",
             head=dict(title=["Strike rate in", "each match-up."],
                       note=f"{g.cells} pairs with {min_balls}+ balls; their overall strike rate is {g.centre:.0f}. "
                            "Green: the batter scored faster than that. Slate: slower."),
             foot="Empty: fewer balls than the minimum, or never met. Hover a cell for balls, runs and dismissals.")
    with st.expander("The grid as a table"):
        table(m[m["balls"] >= min_balls].sort_values("balls", ascending=False),
              {"batter": "Batter", "bowler": "Bowler", "balls": "Balls", "runs": "Runs",
               "dismissals": "Outs", "strike_rate": "SR"},
              height=320, download="matchup-grid")


with tab_grid:
    grid_tab()
