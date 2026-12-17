"""Feature 4 - Batter vs bowler."""

import streamlit as st

from src.analytics import grids
from src.analytics.queries import Filters
from src.dashboard import theme
from src.dashboard.common import (chart, current_filters, empty_note, file_slug, fmt, heatmap,
                                  metric_row, player_name, player_picker, run, scatter, table)

theme.page_header("Batter vs bowler",
                  "Head-to-head records from every ball bowled between two players, and each "
                  "player's strongest and weakest match-ups.", eyebrow="Analysis")
f = current_filters()
# opponents are often overseas players, so pickers here ignore "Indian players only"
f_all = Filters(f.competitions, f.year_from, f.year_to, indian_only=False)

tab_h2h, tab_bat, tab_bowl, tab_grid = st.tabs(["Head to head", "A batter's match-ups",
                                                "A bowler's match-ups", "Match-up grid"])

with tab_h2h:
    c1, c2, _ = st.columns([1, 1, 1])
    with c1:
        batter = player_picker("Batter", f_all, "bat", default="V Kohli", key="mu_batter")
    with c2:
        bowler = player_picker("Bowler", f_all, "bowl", default="SP Narine", key="mu_bowler")
    if batter is not None and bowler is not None:
        h2h = run("head_to_head", batter, bowler, f)
        if h2h.empty:
            empty_note(f"deliveries between {player_name(batter)} and {player_name(bowler)}")
        else:
            t = h2h[h2h["competition"] == "All"].iloc[0]
            sr, outs, balls = t["strike_rate"], int(t["dismissals"]), int(t["balls"])
            bat_n, bowl_n = player_name(batter), player_name(bowler)
            if balls < 30:
                verdict = f"Small sample: only <b>{balls}</b> balls. Read with caution."
            elif outs and balls / outs < 18:
                verdict = (f"<b>{bowl_n}</b> has the upper hand: a dismissal every "
                           f"<b>{balls / outs:.0f}</b> balls.")
            elif sr >= 140:
                verdict = f"<b>{bat_n}</b> dominates, scoring at <b>{sr:.0f}</b> per 100 balls."
            elif sr < 110:
                verdict = (f"<b>{bowl_n}</b> has the upper hand, holding {bat_n} to a strike "
                           f"rate of <b>{sr:.0f}</b>.")
            else:
                verdict = "An even contest."
            theme.callout(verdict)
            metric_row([("Balls", balls), ("Runs", int(t["runs"])), ("Dismissals", outs),
                        ("Strike rate", fmt(sr)), ("Average", fmt(t["average"])),
                        ("Dot ball %", fmt(t["dot_pct"], 1))])
            table(h2h, {"competition": "Competition", "matches": "Matches", "balls": "Balls",
                        "runs": "Runs", "dismissals": "Outs", "strike_rate": "SR",
                        "average": "Avg", "dots": "Dots", "fours": "4s", "sixes": "6s",
                        "dot_pct": "Dot %"})
            st.caption("Dismissals count only wickets credited to the bowler (not run outs). "
                       "Balls exclude wides.")


def matchup_tab(role: str, label: str, default: str, key: str) -> None:
    c1, c2, _ = st.columns([1, 1, 1])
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
    if role == "bat":
        best = df.sort_values("strike_rate", ascending=False).head(10)
        worst = df.sort_values(["dismissals", "strike_rate"], ascending=[False, True]).head(10)
        best_t, worst_t = "Scores freely against", "Dismissed most often by"
    else:
        best = df.sort_values(["dismissals", "strike_rate"], ascending=[False, True]).head(10)
        worst = df.sort_values("strike_rate", ascending=False).head(10)
        best_t, worst_t = "Dismisses most often", "Scored against most freely by"
    cols = {"opponent": "Opponent", "balls": "Balls", "runs": "Runs", "dismissals": "Outs",
            "strike_rate": "SR", "average": "Avg"}
    theme.section(f"{len(df)} {who}", f"at least {min_balls} balls each")
    c3, c4 = st.columns(2, gap="medium")
    with c3:
        st.markdown(f"**{best_t}**")
        table(best, cols)
    with c4:
        st.markdown(f"**{worst_t}**")
        table(worst, cols)
    with st.expander(f"All {len(df)} {who}"):
        table(df, cols, height=420, download=file_slug(player_name(pid), "matchups"))
    chart(scatter(df.assign(bubble=df["dismissals"] + 1), "balls", "strike_rate", "bubble",
                  "opponent", title=f"Every {who[:-1]}: balls faced against strike rate "
                                    "(bubble size = dismissals)",
                  x_title="Balls", y_title="Strike rate"), key=f"{key}_scatter")


with tab_bat:
    matchup_tab("bat", "Batter", "V Kohli", "mu_tab_batter")
with tab_bowl:
    matchup_tab("bowl", "Bowler", "JJ Bumrah", "mu_tab_bowler")


def _grid_pick(bats, bowls):
    """Batter and bowler choices (most runs / wickets first) and the cell minimum."""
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
    lim = float(g.z.abs().max().max()) or 1.0
    chart(heatmap(g.z, g.text, g.hover, title="Strike rate in each match-up",
                  stops=theme.DIVERGING, zmin=-lim, zmax=lim,
                  height=130 + 36 * len(chosen_bat)), key="grid_heat")
    theme.chart_note(f"{g.cells} pairs with {min_balls}+ balls; their overall strike rate is "
                     f"{g.centre:.0f}",
                     caveat="orange = the batter scored faster than that, blue = slower; "
                            "empty = fewer balls than the minimum or never met")
    table(m[m["balls"] >= min_balls].sort_values("balls", ascending=False),
          {"batter": "Batter", "bowler": "Bowler", "balls": "Balls", "runs": "Runs",
           "dismissals": "Outs", "strike_rate": "SR"},
          height=320, download="matchup-grid")


with tab_grid:
    grid_tab()
