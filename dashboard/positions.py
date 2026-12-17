"""Feature 6 - Best historical batting position (a description of past results; the ML
experiment that tried to predict it is reported on the Model report page)."""

import streamlit as st

from src.analytics.queries import best_position
from src.dashboard import theme
from src.dashboard.common import (bar, chart, current_filters, empty_note, file_slug, fmt,
                                  get_models, metric_row, models_missing_note, player_name,
                                  player_picker, run, scatter, table)

theme.page_header("Batting position",
                  "Where in the order a batter has performed best so far. Position is the order "
                  "in which the batter came to the crease, reconstructed from ball-by-ball data.",
                  eyebrow="Analysis")

LOW_SAMPLE_INNINGS = 15   # below this, the position ranking is flagged as tentative
f = current_filters()

c1, c2, _ = st.columns([1, 1, 1])
with c1:
    pid = player_picker("Batter", f, "bat", default="V Kohli", key="pos_player")
with c2:
    min_inns = st.slider("Minimum innings at a position", 1, 30, 5)

if pid is not None:
    df = run("batting_by_position", pid, f)
    if df.empty:
        empty_note("innings")
        st.stop()
    df["impact"] = (df["average"] * df["strike_rate"] / 100).round(2)

    best = best_position(df, min_inns)
    if best is None:
        theme.state("empty", f"No position has {min_inns}+ innings with a dismissal. "
                             "Lower the minimum.")
    else:
        most = df.sort_values("innings", ascending=False).iloc[0]
        bp, mp = int(best["position"]), int(most["position"])
        if bp != mp:
            sub = (f"Highest impact at <b>number {bp}</b>, though most innings have come at "
                   f"<b>number {mp}</b>.")
        else:
            sub = f"Bats most often at the position with the highest impact so far, <b>number {bp}</b>."
        sub += (f" Based on <b>{int(best['innings'])} innings</b> at number {bp}: a record "
                "of what has happened, not a prediction.")
        theme.big_number("Best historical batting position", f"#{bp}", sub)
        if int(best["innings"]) < LOW_SAMPLE_INNINGS:
            theme.state("warning", f"Small sample: this rests on {int(best['innings'])} innings "
                                   f"at number {bp}. Treat it as tentative.")
        metric_row([("Average at #%d" % bp, fmt(best["average"])),
                    ("Strike rate at #%d" % bp, fmt(best["strike_rate"])),
                    ("Innings at #%d" % bp, int(best["innings"])),
                    ("Impact", fmt(best["impact"]), "average x strike rate / 100")])

    with st.expander("How this is worked out, and its limits"):
        st.markdown(
            f"""
**Impact = batting average × strike rate ÷ 100**: the runs a batter tends to make per
dismissal, weighted by how quickly they make them. Positions with fewer innings than the
minimum set above, or with no dismissal (so no average), are not ranked.

This describes **what has happened**, not what is optimal next time:
- A batter moved down the order often comes in with few overs left, so a lower average
  there can reflect the situation rather than ability.
- Positions are not assigned at random: a batter is usually sent in where the team expects
  them to do well.
- Opposition, venue and match situation are not taken into account.
- Positions with few innings are noisy; below {LOW_SAMPLE_INNINGS} innings the result is
  flagged as tentative.

A model that tried to predict a batter's best position did not beat simple baselines, so it
is not used here (see Model report).
""")

    df["pos_label"] = "#" + df["position"].astype(int).astype(str)
    c3, c4 = st.columns(2, gap="medium")
    with c3:
        colors = [theme.SERIES[0] if best is not None and p == best["position"] else theme.MUTED_MARK
                  for p in df["position"]]
        fig = bar(df, "pos_label", "impact", title="Impact by position")
        fig.update_traces(marker_color=colors)
        chart(fig, key="pos_impact")
    with c4:
        chart(bar(df, "pos_label", "innings", title="Innings by position", fmt_spec=","),
              key="pos_innings")
    theme.chart_note(f"{int(df['innings'].sum())} innings at {len(df)} positions",
                     caveat="impact = average x strike rate / 100; highlighted bar = best "
                            f"position with {min_inns}+ innings")

    chart(scatter(df, "average", "strike_rate", "innings", "pos_label", text="pos_label",
                  title="Average v strike rate by position",
                  x_title="Batting average", y_title="Strike rate", height=400),
          key="pos_scatter")

    theme.section("Numbers")
    table(df, {"position": "Position", "innings": "Inns", "runs": "Runs", "balls": "Balls",
               "outs": "Outs", "average": "Avg", "strike_rate": "SR", "impact": "Impact",
               "highest": "HS", "fifties": "50s", "hundreds": "100s",
               "boundary_pct": "Boundary %"},
          download=file_slug(player_name(pid), "batting-positions"))

    with st.expander("Can machine learning predict the best position? (tested: not with this data)"):
        bundle = get_models()
        pos = bundle.metrics.get("best_position") if bundle else None
        if not pos:
            models_missing_note()
        else:
            st.markdown(
                f"""
We trained a model that learns which **batting styles** (strike rate, boundary %, dot %,
six share, balls per dismissal) succeed at which positions, and tested it on
**{pos['players_with_2plus_positions']} players it never saw**.

| Method | Picks the player's actual best position |
|---|---|
| ML style model | **{pos['top1_accuracy_model']:.0%}** |
| "Position they bat at most" | {pos['top1_accuracy_most_used_position']:.0%} |
| Random choice | {pos['top1_accuracy_random']:.0%} |

The model does **not** beat simple baselines, so its recommendations are not shown.
Players rarely bat far from their usual slot, so the data cannot reveal how a specific
player would do somewhere new. The recommendation above is therefore the
**historical** one, computed directly from the player's own innings.
""")
