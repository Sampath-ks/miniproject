"""Feature 6 - Best batting position (historical recommendation; ML tested and reported)."""

import plotly.express as px
import streamlit as st

from src.analytics.queries import best_position
from src.dashboard.common import (chart, current_filters, empty_note, fmt, get_models,
                                  metric_row, models_missing_note, player_picker, run,
                                  style_fig, table)

st.title("Best batting position")
st.caption("Batting position = the order in which the batter came to the crease, "
           "reconstructed from ball-by-ball data.")
f = current_filters()

pid = player_picker("Batter", f, "bat", default="V Kohli", key="pos_player")
min_inns = st.slider("Minimum innings at a position to be considered", 1, 30, 5)

if pid is not None:
    df = run("batting_by_position", pid, f)
    if df.empty:
        empty_note("innings")
        st.stop()
    df["impact"] = (df["average"] * df["strike_rate"] / 100).round(2)

    best = best_position(df, min_inns)
    if best is None:
        st.warning(f"No position has {min_inns}+ innings with a dismissal. Lower the minimum.")
    else:
        most = df.sort_values("innings", ascending=False).iloc[0]
        metric_row([("Best position", f"#{int(best['position'])}"),
                    ("Average there", fmt(best["average"])),
                    ("Strike rate there", fmt(best["strike_rate"])),
                    ("Innings there", int(best["innings"])),
                    ("Most-used position", f"#{int(most['position'])}")])
        if int(best["position"]) != int(most["position"]):
            st.success(f"Performs best at **#{int(best['position'])}**, but has batted most "
                       f"often at **#{int(most['position'])}**.")
        else:
            st.success(f"Already bats most often at the best position, "
                       f"**#{int(best['position'])}**.")
        st.caption("Best = highest *impact* (average x strike rate / 100) among positions with "
                   "enough innings. It rewards scoring both consistently and quickly.")

    c1, c2 = st.columns(2)
    with c1:
        fig = px.bar(df, x="position", y="innings", text_auto=True, title="Innings per position")
        fig.update_traces(marker_color="#CBD5E1")
        fig.update_xaxes(dtick=1)
        chart(style_fig(fig, 320))
    with c2:
        fig = px.bar(df, x="position", y="impact", text_auto=True,
                     title="Impact (avg x SR / 100) per position")
        colors = ["#2563EB" if best is not None and p == best["position"] else "#93C5FD"
                  for p in df["position"]]
        fig.update_traces(marker_color=colors)
        fig.update_xaxes(dtick=1)
        chart(style_fig(fig, 320))

    fig = px.scatter(df, x="average", y="strike_rate", size="innings", text="position",
                     title="Average vs strike rate by position (bubble = innings)")
    fig.update_traces(textposition="middle center", marker=dict(color="#2563EB", opacity=0.5))
    fig.update_layout(hovermode="closest")
    chart(style_fig(fig, 400))

    table(df, {"position": "Position", "innings": "Inns", "runs": "Runs", "balls": "Balls",
               "outs": "Outs", "average": "Avg", "strike_rate": "SR", "impact": "Impact",
               "highest": "HS", "fifties": "50s", "hundreds": "100s",
               "boundary_pct": "Boundary %"})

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
