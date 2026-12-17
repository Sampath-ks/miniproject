"""Machine learning - model report: how the forecasts are made, how they were
tested season by season, and when the dashboard uses the model."""

import pandas as pd
import streamlit as st

from src.dashboard import theme
from src.dashboard.common import chart, get_models, hbar, hchart, line, metric_row, models_missing_note

theme.page_header("Model report",
                  "How the next-innings forecasts are made, how they were tested season by "
                  "season, and when the dashboard trusts the model over recent form.",
                  eyebrow="Machine learning")
bundle = get_models()
if bundle is None:
    models_missing_note()
    st.stop()

m = bundle.metrics
proto, targets = m.get("protocol"), m.get("targets", {})
if not proto or not targets:
    theme.state("warning", "The saved model predates the current evaluation. Rebuild it with:")
    st.code("python scripts/train_models.py", language="powershell")
    st.stop()

info = bundle.info
LABELS = proto["method_labels"]
TITLES = {"batting_runs": ("Batting: runs per innings", "runs"),
          "batting_strike_rate": ("Batting: strike rate", "SR"),
          "bowling_wickets": ("Bowling: wickets per innings", "wickets"),
          "bowling_economy": ("Bowling: economy", "runs per over")}
FEATURES = {
    "log_prev_inns": "Innings played so far", "career_rpi": "Career runs per innings",
    "career_sr": "Career strike rate", "career_boundary_pct": "Career boundary %",
    "career_out_rate": "Career dismissal rate", "form_rpi": "Last-10 runs per innings",
    "form_sr": "Last-10 strike rate", "usual_position": "Usual batting position",
    "position": "Batting position", "position_delta": "Position v usual position",
    "innings_number": "Batting first or chasing", "env_rpb": "League scoring level",
    "comp_IPL": "Competition: IPL", "comp_SMAT": "Competition: SMAT",
    "comp_T20I": "Competition: T20I", "career_econ": "Career economy",
    "career_wpb": "Career wickets per ball", "career_balls_per_inn": "Career balls per innings",
    "career_dot_pct": "Career dot-ball %", "form_econ": "Last-10 economy",
    "form_wpi": "Last-10 wickets per innings"}

seasons = proto["test_seasons"]
n_model = sum(1 for t in targets.values() if t["decision"]["used"] == "model")
metric_row([("Test seasons", f"{seasons[0]}-{seasons[-1]}", f"{len(seasons)} separate tests"),
            ("Data up to", info.get("last_match_in_training", "-")),
            ("Trained", str(info.get("trained_at", "-"))[:10], f"model version {bundle.version}"),
            ("Forecasts from the model", f"{n_model} of {len(targets)}",
             "the rest use last-10 form" if n_model < len(targets) else "all beat last-10 form")])

# ---------------------------------------------------------------- decision
theme.section("Decision and results", "which forecasts use the model, and how they scored")
rows = []
for key, t in targets.items():
    d, iv = t["decision"], t.get("intervals", {})
    used = d["used"]
    rows.append({
        "Forecast": TITLES[key][0],
        "Shown on the dashboard": "ML model" if used == "model" else "Last-10 form",
        "Error, ML model": d["model_error"],
        "Error, last-10 form": d["last10_error"],
        "80% range": ("shown" if iv.get("shipped") else "not shown") if iv else "not offered",
        "Range coverage": f"{iv[used]['coverage']:.1%}" if iv.get(used) else "-",
    })
st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", placeholder="-")
st.caption(
    f"Rule: {proto['decision_rule']} Error = average gap between the pre-season forecast "
    "and the player's actual season average (player-seasons with 5+ innings). A range is "
    "shown only if, on later seasons, it "
    f"contained the actual result {proto['interval_level']:.0%} of the time, give or take "
    f"{proto['interval_tolerance'] * 100:.0f} points.")



def _join(items: list) -> str:
    return " and ".join([", ".join(items[:-1]), items[-1]]) if len(items) > 1 else "".join(items)


def _pre(t: dict, method: str):
    return t["pooled"][method]["season"].get("pre_season_mae")


beats_career = [TITLES[k][0].split(": ")[1] for k, t in targets.items()
                if _pre(t, "model") is not None and _pre(t, "model") < _pre(t, "career")]
not_career = [TITLES[k][0].split(": ")[1] for k, t in targets.items()
              if _pre(t, "model") is not None and _pre(t, "model") >= _pre(t, "career")]
alone_better = [TITLES[k][0].split(": ")[1] for k, t in targets.items()
                if _pre(t, "unblended") is not None and _pre(t, "unblended") < _pre(t, "model")]
notes = []
if not_career:
    notes.append("Against the player's own **career average**, the model has lower pre-season "
                 f"error for {_join(beats_career) or 'none of the forecasts'}, but not for "
                 f"{_join(not_career)}: there it is no better than the career figure.")
if alone_better:
    notes.append(f"The **model alone** scored slightly better than the 50/50 blend for "
                 f"{_join(alone_better)}. The blend weight is not re-tuned on these seasons "
                 "(that would be tuning on the test); it will be re-checked on the first new "
                 "season.")
if notes:
    st.markdown("\n\n".join(notes))

# ---------------------------------------------------------------- method
theme.section("Method", "objective, model and test design")
st.markdown(
    f"""
**What is forecast:** a player's next innings: runs and strike rate for batters, wickets
and economy for bowlers. The forecasts feed the **Player comparison** page.

**The model:** gradient-boosted trees (scikit-learn `HistGradientBoostingRegressor`) on
features built only from innings *before* the one being forecast: smoothed career figures,
last-10-innings form, batting position, competition, batting first or chasing, and the
league's recent scoring level. Its output is blended 50/50 with smoothed last-10 form.

**How it was tested (rolling origin):** for each season from {seasons[0]} to {seasons[-1]},
everything (models, averages, scoring level) was fitted on earlier seasons only, then
scored on that season. Only players with {proto['min_previous_innings']}+ earlier innings
are scored. Every method is scored on exactly the same innings.

**Ranges:** each forecast's 80% range is learned from how far the previous season's
forecasts were from what happened, grouped by forecast size, then checked on the next
season. One T20 innings is very random, so the ranges are wide; that is the honest answer.
"""
)
if proto.get("decision_rule_history"):
    with st.expander("Why the rule uses pre-season forecasts"):
        st.markdown(proto["decision_rule_history"] + " The in-season figures are still listed "
                    "in the tables below for reference.")
theme.section("Limitations")
theme.callout(
    "<b>Limits of this test.</b> These seasons were looked at while the model was being "
    "designed, so the scores are somewhat optimistic. The design was locked on "
    f"{proto['choices_locked_on']}; the first season added after "
    f"{info.get('last_match_in_training', 'the training data')} will be the first true test.")

# ---------------------------------------------------------------- per target
COMPARE = ["model", "last10", "career"]
SHORT = {"model": "ML model", "last10": "Last 10 innings", "career": "Career average"}
for key, t in targets.items():
    title, unit = TITLES[key]
    theme.section(title, f"evaluation \u00b7 {t['pooled']['model']['n']:,} test innings")
    bs = pd.DataFrame(t["by_season"])
    plot = bs[bs["method"].isin(COMPARE)].dropna(subset=["pre_season_mae"]).assign(
        Method=lambda d: d["method"].map(LABELS))
    if not plot.empty:
        # short legend names, so the legend fits on one row on a phone
        plot = plot.assign(Method=plot["method"].map(SHORT).fillna(plot["Method"]))
        fig = line(plot, "test_year", "pre_season_mae", color="Method",
                   title="Pre-season error by test season", height=320, y_fmt=".2f")
        chart(fig, key=f"ml_season_{key}")
        theme.chart_note(unit=f"error in {unit}", caveat="lower is better")
    pooled = pd.DataFrame([
        {"Method": LABELS.get(k, k), "Innings": v["n"], "Per-innings MAE": v["innings_mae"],
         "Per-innings RMSE": v["innings_rmse"], "Bias": v["bias"],
         "Pre-season error": v["season"].get("pre_season_mae"),
         "Pre-season ranking correlation": v["season"].get("pre_season_spearman"),
         "Player-seasons": v["season"].get("player_seasons"),
         "In-season error (biased)": v["season"].get("mae")}
        for k, v in t["pooled"].items()])
    st.dataframe(pooled, hide_index=True, width="stretch", placeholder="-")

# ---------------------------------------------------------------- ranges
theme.section("Prediction ranges", "how often the 80% range held the real result")
iv_rows = []
for key, t in targets.items():
    iv = t.get("intervals")
    if not iv:
        continue
    for method in ("model", "last10"):
        if method in iv:
            iv_rows.append({"Forecast": TITLES[key][0], "Method": LABELS[method],
                            "Coverage (target 80%)": iv[method]["coverage"],
                            "Average width": iv[method]["mean_width"],
                            "Innings checked": iv[method]["n"]})
if iv_rows:
    st.dataframe(pd.DataFrame(iv_rows), hide_index=True, width="stretch", placeholder="-",
                 column_config={"Coverage (target 80%)":
                                st.column_config.NumberColumn(format="percent")})
st.caption("Strike rate has no range: in a short innings it swings too much to be useful "
           "(3 balls can mean 0 or 200).")

# ---------------------------------------------------------------- importance
with_imp = {k: t["importance"] for k, t in targets.items() if t.get("importance")}
if with_imp:
    theme.section("What the model relies on", f"season {proto.get('importance_season')}")
    pick = st.segmented_control("Forecast", list(with_imp), default=list(with_imp)[0],
                                format_func=lambda k: TITLES[k][0], key="ml_imp") \
        or list(with_imp)[0]
    imp = pd.DataFrame(with_imp[pick]).head(10).assign(
        Feature=lambda d: d["feature"].map(FEATURES).fillna(d["feature"]))
    fig = hbar(imp, "importance", "Feature", height=380, fmt_spec=".3f",
               title="Increase in error when the feature is shuffled")
    hchart(fig, key="ml_importance")
    st.caption("Permutation importance on the most recent test season (fixed random seed). It "
               "shows what the model uses to make its forecast, not what causes performance.")

pos = m.get("best_position")
if pos:
    theme.section("Failed experiment: predicting the best batting position", "tested, not used")
    st.markdown(
        f"""
A second model learned which batting styles succeed at which positions and was tested on
{pos['players_with_2plus_positions']} held-out players. It picked their actual best
position **{pos['top1_accuracy_model']:.0%}** of the time, against
**{pos['top1_accuracy_most_used_position']:.0%}** for "the position they bat at most" and
{pos['top1_accuracy_random']:.0%} for random choice. **It does not beat the baselines, so it
is not used.** The Batting position page uses the historical record instead.
"""
    )
