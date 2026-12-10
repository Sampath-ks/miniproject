"""Machine learning - model report: how the models were built and how accurate they are."""

import pandas as pd
import plotly.express as px
import streamlit as st

from src.dashboard.common import chart, get_models, models_missing_note, style_fig

st.title("Model report")
bundle = get_models()
if bundle is None:
    models_missing_note()
    st.stop()

m = bundle.metrics
split = m["split"]

st.markdown(
    f"""
**What is predicted:** a player's *expected* output in their next innings: runs and
strike rate for batters, wickets and economy for bowlers. These feed the
**Player comparison** page.

**How:** gradient-boosted trees (scikit-learn `HistGradientBoostingRegressor`) on
features built only from innings *before* the one being predicted: smoothed career
averages, last-10-innings form, batting position, competition, batting first or chasing,
and the league's recent scoring level. Runs and economy are modelled *relative to the
scoring level*, so the model copes with T20 scoring rising over time. The final
prediction blends the model 50/50 with last-10 form (weight chosen on a validation season).

**How it was tested:** trained on seasons up to **{split['train_until']}**, tested on
**{split['test_from']}+**, which the model never saw. Only players with
{split['min_previous_innings']}+ earlier innings are scored. Each model is compared
with simple baselines.
"""
)

LABELS = {"model": "ML model (blend)", "baseline_league_avg": "League average",
          "baseline_career_avg": "Player's career average",
          "baseline_career_sr": "Player's career strike rate",
          "baseline_career_econ": "Player's career economy",
          "baseline_last10": "Last-10-innings form"}


def section(key: str, title: str, unit: str) -> None:
    block = m.get(key)
    if not block:
        return
    rows = []
    for name, v in block.items():
        if not isinstance(v, dict):
            continue
        rows.append({"Method": LABELS.get(name, name),
                     f"Per-innings error (RMSE, {unit})": v.get("innings_rmse"),
                     "Bias": v.get("bias"),
                     f"Season-average error ({unit})": v.get("season", {}).get("mae"),
                     "Season ranking correlation": v.get("season", {}).get("spearman")})
    df = pd.DataFrame(rows)
    st.subheader(title)
    st.dataframe(df, hide_index=True, width="stretch")
    plot = df.dropna(subset=["Season ranking correlation"])
    fig = px.bar(plot, x="Season ranking correlation", y="Method", orientation="h",
                 text_auto=".2f", title="Season ranking correlation (higher is better)")
    fig.update_traces(marker_color=["#2563EB" if s.startswith("ML") else "#CBD5E1"
                                    for s in plot["Method"]])
    fig.update_layout(hovermode="closest", xaxis_range=[0, 1])
    chart(style_fig(fig, 240))


section("batting_runs", "Batting: runs per innings", "runs")
section("batting_strike_rate", "Batting: strike rate", "SR")
section("bowling_wickets", "Bowling: wickets per innings", "wkts")
section("bowling_economy", "Bowling: economy", "runs/over")

st.subheader("How to read this")
st.markdown(
    """
- **Per-innings error:** how far a single-innings prediction typically is from what happened.
  It is large for every method, because one T20 innings is very random (a top batter can
  make 0 or 90).
- **Season-average error / ranking:** average each player's predictions over a season and
  compare with what they actually averaged. This is what matters when comparing players.
- **Result:** the ML model beats the player's own career average on every target and
  measure, and is the most accurate per innings. Last-10 form is a strong baseline at
  season level; the 50/50 blend is close to it there while staying more accurate per innings.
"""
)

pos = m.get("best_position")
if pos:
    st.subheader("Experiment: predicting the best batting position")
    st.markdown(
        f"""
A second model learned which batting styles succeed at which positions and was tested on
{pos['players_with_2plus_positions']} held-out players. It picked their actual best
position **{pos['top1_accuracy_model']:.0%}** of the time, against
**{pos['top1_accuracy_most_used_position']:.0%}** for "the position they bat at most" and
{pos['top1_accuracy_random']:.0%} for random choice. **It does not beat the baselines, so it
is not used.** The Best batting position page uses the historical recommendation instead.
"""
    )
