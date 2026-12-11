"""Feature 4 - Batter vs bowler."""

import streamlit as st

from src.analytics.queries import Filters
from src.dashboard import theme
from src.dashboard.common import (chart, current_filters, empty_note, fmt, metric_row,
                                  player_name, player_picker, run, scatter, table)

theme.page_header("Batter vs bowler",
                  "Head-to-head records from every ball bowled between two players, and each "
                  "player's strongest and weakest match-ups.", eyebrow="Analysis")
f = current_filters()
# opponents are often overseas players, so pickers here ignore "Indian players only"
f_all = Filters(f.competitions, f.year_from, f.year_to, indian_only=False)

tab_h2h, tab_bat, tab_bowl = st.tabs(["Head to head", "A batter's match-ups",
                                      "A bowler's match-ups"])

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
    chart(scatter(df.assign(bubble=df["dismissals"] + 1), "balls", "strike_rate", "bubble",
                  "opponent", title=f"Every {who[:-1]}: balls faced against strike rate "
                                    "(bubble size = dismissals)",
                  x_title="Balls", y_title="Strike rate"), key=f"{key}_scatter")


with tab_bat:
    matchup_tab("bat", "Batter", "V Kohli", "mu_tab_batter")
with tab_bowl:
    matchup_tab("bowl", "Bowler", "JJ Bumrah", "mu_tab_bowler")
