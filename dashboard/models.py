"""Machine learning - model report: how the forecasts are made, how they were
tested season by season, and when the dashboard uses the model.

Composition: the question first (does the model beat recent form?), answered
forecast by forecast as a duel of errors, then the error in every test
season as lines, how often the 80% ranges held against their target, and
what the model relies on. Every figure comes from the saved evaluation;
the full tables stay one click away."""

import pandas as pd
import streamlit as st

from src.dashboard import ui
from src.dashboard.blocks import fig, figures, masthead, num
from src.dashboard.common import get_models, models_missing_note

bundle = get_models()
if bundle is None:
    models_missing_note()
    st.stop()

m = bundle.metrics
proto, targets = m.get("protocol"), m.get("targets", {})
if not proto or not targets:
    st.warning("The saved model predates the current evaluation. Rebuild it with:")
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
masthead("ml_mh", ["Does the model", "beat recent form?"], kicker="Model report", size="l",
         lede="How the next-innings forecasts are made, how they were tested season by season, "
              "and when the dashboard trusts the model over a player's last ten innings.")
figures("ml_figs", [
    fig("Forecasts from the model", None, text=f"{n_model} of {len(targets)}", accent=True,
        note="the rest use last-10 form" if n_model < len(targets) else "all beat last-10 form"),
    fig("Test seasons", None, text=f"{seasons[0]}\u2013{seasons[-1]}", note=f"{len(seasons)} separate tests"),
    fig("Data up to", None, text=str(info.get("last_match_in_training", "-"))),
    fig("Trained", None, text=str(info.get("trained_at", "-"))[:10], note=f"model version {bundle.version}")],
    lead=False, count=False, space="l")

# ---------------------------------------------------------------- decision
ui.block("versus", "ml_duel", bare=True, space="xl",
         a=dict(name="ML model"), b=dict(name="Last-10 form"),
         head=dict(title=["Error against error."],
                   note="Average gap between the pre-season forecast and the player's actual season average, "
                        "in each forecast's own unit. Lower is better; the lower error is lit."),
         rows=[dict(label=f"{TITLES[k][0]} ({TITLES[k][1]})", a=num(t["decision"]["model_error"]),
                    b=num(t["decision"]["last10_error"]), digits=2, lower=True) for k, t in targets.items()])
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
items = []
if not_career:
    items.append(dict(b="Against the player's own career average,",
                      text=f"the model has lower pre-season error for {_join(beats_career) or 'none of the forecasts'}, "
                           f"but not for {_join(not_career)}: there it is no better than the career figure."))
if alone_better:
    items.append(dict(b="The model alone",
                      text=f"scored slightly better than the 50/50 blend for {_join(alone_better)}. The blend weight is "
                           "not re-tuned on these seasons (that would be tuning on the test); it will be re-checked "
                           "on the first new season."))
if items:
    ui.block("notes", "ml_notes", items=items, space="s")

# ---------------------------------------------------------------- per season
COMPARE = [("model", "a"), ("last10", "b"), ("career", "c")]
SHORT = {"model": "ML model", "last10": "Last 10 innings", "career": "Career average"}
sets = []
for key, t in targets.items():
    bs = pd.DataFrame(t["by_season"]).dropna(subset=["pre_season_mae"])
    if bs.empty:
        continue
    sets.append(dict(key=key, label=TITLES[key][0].split(": ")[1].capitalize(), digits=2,
                     unit=f"error in {TITLES[key][1]}",
                     foot=f"{TITLES[key][0]}. Lower is better. {t['pooled']['model']['n']:,} test innings.",
                     series=[dict(name=SHORT[meth], role=rl,
                                  pts=[[int(r.test_year), num(r.pre_season_mae)]
                                       for r in bs[bs["method"] == meth].itertuples()])
                             for meth, rl in COMPARE if (bs["method"] == meth).any()]))
if sets:
    ui.block("lines", "ml_seasons", sets=sets, space="xl",
             head=dict(title=["Every test season."],
                       note="Pre-season error of each method, one season at a time. Pick a forecast."))
with st.expander("Pooled results for each forecast"):
    for key, t in targets.items():
        st.markdown(f"**{TITLES[key][0]}** ({t['pooled']['model']['n']:,} test innings)")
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
iv_rows = []
for key, t in targets.items():
    iv = t.get("intervals")
    if not iv:
        continue
    for method in ("model", "last10"):
        if method in iv:
            iv_rows.append({"key": key, "method": method, "Forecast": TITLES[key][0], "Method": LABELS[method],
                            "Coverage (target 80%)": iv[method]["coverage"],
                            "Average width": iv[method]["mean_width"],
                            "Innings checked": iv[method]["n"]})
if iv_rows:
    ivd = pd.DataFrame(iv_rows)
    level = proto["interval_level"] * 100
    ui.block("bars", "ml_cover", height=240, space="xl",
             head=dict(title=["Did the 80% ranges", "hold?"],
                       note="How often the real result fell inside the forecast's 80% range, on later seasons. "
                            f"A range is shown only within {proto['interval_tolerance'] * 100:.0f} points of the target."),
             sets=[dict(key=meth, label=SHORT[meth], digits=1, unit="% of innings", axis="cat",
                        ref=dict(v=level, label=f"Target {level:.0f}%"),
                        bars=[dict(x=r["key"], label=TITLES[r["key"]][0].split(": ")[1].capitalize(),
                                   v=100 * r["Coverage (target 80%)"],
                                   tip=f"{100 * r['Coverage (target 80%)']:.1f}% of {r['Innings checked']:,} innings; "
                                       f"average width {r['Average width']:.2f}")
                              for r in ivd[ivd["method"] == meth].to_dict("records")])
                   for meth in ("model", "last10") if (ivd["method"] == meth).any()],
             )
    with st.expander("Ranges in numbers"):
        st.dataframe(ivd.drop(columns=["key", "method"]), hide_index=True, width="stretch", placeholder="-",
                     column_config={"Coverage (target 80%)": st.column_config.NumberColumn(format="percent")})
st.caption("Strike rate has no range: in a short innings it swings too much to be useful "
           "(3 balls can mean 0 or 200).")

# ---------------------------------------------------------------- importance
with_imp = {k: t["importance"] for k, t in targets.items() if t.get("importance")}
if with_imp:
    with st.container(key="ctl_ml_imp"):
        pick = st.segmented_control("Forecast", list(with_imp), default=list(with_imp)[0],
                                    format_func=lambda k: TITLES[k][0], key="ml_imp") \
            or list(with_imp)[0]
    imp = pd.DataFrame(with_imp[pick]).head(10).assign(
        Feature=lambda d: d["feature"].map(FEATURES).fillna(d["feature"]))
    ui.block("rank", "ml_importance", open=False, show=10, space="s",
             head=dict(title=["What the model", "relies on."],
                       note=f"Increase in error when the feature is shuffled, season {proto.get('importance_season')}."),
             rows=[dict(id=str(r.feature), name=r.Feature, m=dict(importance=num(r.importance))) for r in imp.itertuples()],
             sorts=[dict(key="importance", label="Importance", digits=3)],
             foot="Permutation importance on the most recent test season (fixed random seed). It shows what the "
                  "model uses to make its forecast, not what causes performance.")

# ---------------------------------------------------------------- method
st.markdown("### Method")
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
                    "in the tables above for reference.")
ui.block("notes", "ml_limits", tone="warn", space="s",
         head=dict(title=["Limitations."]),
         items=[dict(b="Limits of this test.",
                     text="These seasons were looked at while the model was being designed, so the scores are "
                          f"somewhat optimistic. The design was locked on {proto['choices_locked_on']}; the first "
                          f"season added after {info.get('last_match_in_training', 'the training data')} will be the "
                          "first true test.")])

pos = m.get("best_position")
if pos:
    st.markdown("### Failed experiment: predicting the best batting position")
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
