"""Feature 4 - Batter vs bowler."""

import plotly.express as px
import streamlit as st

from src.analytics.queries import Filters
from src.dashboard.common import (COMPETITION_COLORS, chart, current_filters, empty_note,
                                  fmt, metric_row, player_name, player_picker, run, style_fig,
                                  table)

st.title("Batter vs bowler")
f = current_filters()
# opponents can be overseas players, so the picker for the other side ignores
# the "Indian players only" filter
f_all = Filters(f.competitions, f.year_from, f.year_to, indian_only=False)

tab_h2h, tab_bat, tab_bowl = st.tabs(["Head to head", "A batter's match-ups",
                                      "A bowler's match-ups"])

with tab_h2h:
    c1, c2 = st.columns(2)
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
            metric_row([("Balls", int(t["balls"])), ("Runs", int(t["runs"])),
                        ("Dismissals", int(t["dismissals"])),
                        ("Strike rate", fmt(t["strike_rate"])),
                        ("Average", fmt(t["average"])), ("Dot %", fmt(t["dot_pct"], 1))])
            sr, outs, balls = t["strike_rate"], int(t["dismissals"]), int(t["balls"])
            if balls < 30:
                verdict = "Small sample - fewer than 30 balls, read with caution."
            elif outs and balls / outs < 18:
                verdict = f"Bowler on top: a dismissal every {balls / outs:.0f} balls."
            elif sr >= 140:
                verdict = "Batter on top: scoring at 140+ against this bowler."
            elif sr < 110:
                verdict = "Bowler on top: batter kept below a strike rate of 110."
            else:
                verdict = "Fairly even contest."
            st.info(verdict)
            table(h2h, {"competition": "Competition", "matches": "Matches", "balls": "Balls",
                        "runs": "Runs", "dismissals": "Outs", "strike_rate": "SR",
                        "average": "Avg", "dots": "Dots", "fours": "4s", "sixes": "6s",
                        "dot_pct": "Dot %"})
            st.caption("Dismissals count only wickets credited to the bowler (not run outs). "
                       "Balls exclude wides.")


def matchup_tab(role: str, label: str, default: str, key: str, filters: Filters) -> None:
    pid = player_picker(label, filters, role, default=default, key=key)
    if pid is None:
        return
    min_balls = st.slider("Minimum balls in the match-up", 6, 60, 18, key=f"{key}_min")
    df = run("matchups", pid, f, role, min_balls)
    if df.empty:
        empty_note("match-ups")
        return
    who = "bowlers" if role == "bat" else "batters"
    st.markdown(f"**{len(df)} {who}** faced at least {min_balls} balls")
    c1, c2 = st.columns(2)
    if role == "bat":
        best = df.sort_values("strike_rate", ascending=False).head(10)
        worst = df.sort_values(["dismissals", "strike_rate"], ascending=[False, True]).head(10)
        best_t, worst_t = "Dominates (highest SR)", "Struggles against (most dismissals)"
    else:
        best = df.sort_values(["dismissals", "strike_rate"], ascending=[False, True]).head(10)
        worst = df.sort_values("strike_rate", ascending=False).head(10)
        best_t, worst_t = "Bunnies (most dismissals)", "Gets attacked by (highest SR)"
    cols = {"opponent": "Opponent", "balls": "Balls", "runs": "Runs", "dismissals": "Outs",
            "strike_rate": "SR", "average": "Avg"}
    with c1:
        st.markdown(f"**{best_t}**")
        table(best, cols)
    with c2:
        st.markdown(f"**{worst_t}**")
        table(worst, cols)
    fig = px.scatter(df, x="balls", y="strike_rate", size=df["dismissals"] + 1,
                     hover_name="opponent", title=f"All {who}: balls vs strike rate "
                                                  "(bubble = dismissals)")
    fig.update_traces(marker=dict(color=COMPETITION_COLORS["IPL"], opacity=0.55))
    fig.update_layout(hovermode="closest")
    chart(style_fig(fig, 420))


with tab_bat:
    matchup_tab("bat", "Batter", "V Kohli", "mu_tab_batter", f)
with tab_bowl:
    matchup_tab("bowl", "Bowler", "JJ Bumrah", "mu_tab_bowler", f)
