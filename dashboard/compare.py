"""Feature 3 - Player comparison: statistics plus ML next-innings prediction."""

import pandas as pd
import plotly.express as px
import streamlit as st

from src.dashboard import theme
from src.dashboard.common import (COMPETITION_LABELS, chart, current_filters, empty_note,
                                  get_models, line, models_missing_note, player_name,
                                  player_picker, run, style_fig, table)

theme.page_header("Player comparison",
                  "Two players side by side across competitions, seasons and match phases, "
                  "with a machine-learning forecast of the next innings.", eyebrow="Analysis")
f = current_filters()

c0, c1, c2 = st.columns([0.8, 1, 1])
with c0:
    mode = st.segmented_control("Compare", ["Batters", "Bowlers"], default="Batters",
                                key="cmp_mode") or "Batters"
role = "bat" if mode == "Batters" else "bowl"
with c1:
    a = player_picker("Player A", f, role, default="V Kohli" if role == "bat" else "JJ Bumrah",
                      key=f"cmp_a_{role}")
with c2:
    b = player_picker("Player B", f, role, default="RG Sharma" if role == "bat" else "YS Chahal",
                      key=f"cmp_b_{role}")

if a is None or b is None:
    st.stop()
if a == b:
    st.info("Pick two different players.")
    st.stop()

name_a, name_b = player_name(a), player_name(b)
COLORS = {name_a: theme.PLAYER_A, name_b: theme.PLAYER_B}

if role == "bat":
    sa, sb = run("batting_summary", a, f), run("batting_summary", b, f)
    metrics = [("innings", "Innings", False, ",.0f", True), ("runs", "Runs", False, ",.0f", False),
               ("average", "Average", False, ".2f", False),
               ("strike_rate", "Strike rate", False, ".2f", False),
               ("fifties", "Fifties", False, ",.0f", False),
               ("hundreds", "Hundreds", False, ",.0f", False),
               ("boundary_pct", "Boundary %", False, ".1f", False),
               ("dot_pct", "Dot ball %", True, ".1f", False)]
    yearly_q, trend_y, trend_title = "batting_by_year", "runs", "Runs per year"
    phase_q, phase_y, phase_title = "batting_by_phase", "strike_rate", "Strike rate by phase"
else:
    sa, sb = run("bowling_summary", a, f), run("bowling_summary", b, f)
    metrics = [("innings", "Innings", False, ",.0f", True),
               ("wickets", "Wickets", False, ",.0f", False),
               ("economy", "Economy", True, ".2f", False),
               ("average", "Average", True, ".2f", False),
               ("strike_rate", "Balls per wicket", True, ".2f", False),
               ("dot_pct", "Dot ball %", False, ".1f", False),
               ("four_wkt_hauls", "4-wicket hauls", False, ",.0f", False)]
    yearly_q, trend_y, trend_title = "bowling_by_year", "wickets", "Wickets per year"
    phase_q, phase_y, phase_title = "bowling_by_phase", "economy", "Economy by phase"

ta = sa[sa["competition"] == "All"]
tb = sb[sb["competition"] == "All"]
if ta.empty or tb.empty:
    empty_note("records for one of the players")
    st.stop()
ta, tb = ta.iloc[0], tb.iloc[0]

def _num(v):
    return None if v is None or pd.isna(v) else float(v)

theme.versus(name_a, name_b, [
    {"label": label, "a": _num(ta.get(key)), "b": _num(tb.get(key)), "fmt": spec,
     "lower_better": lower, "neutral": neutral}
    for key, label, lower, spec, neutral in metrics])
st.caption("The brighter value leads. Lower is better for economy, average and balls per wicket "
           "when bowling, and for dot ball % when batting.")

both = pd.concat([sa.assign(player=name_a), sb.assign(player=name_b)])
by_comp = both[both["competition"] != "All"]
first_metric, first_title = (("average", "Average by competition") if role == "bat"
                             else ("wickets", "Wickets by competition"))
second_metric, second_title = (("strike_rate", "Strike rate by competition") if role == "bat"
                               else ("economy", "Economy by competition"))

theme.section("By competition")
c1, c2 = st.columns(2, gap="medium")
for col, metric, title, k in ((c1, first_metric, first_title, "cmp_c1"),
                              (c2, second_metric, second_title, "cmp_c2")):
    with col:
        fig = px.bar(by_comp, x="competition", y=metric, color="player", barmode="group",
                     color_discrete_map=COLORS, text_auto=".3~f", title=title)
        fig.update_traces(marker_line_width=0, textposition="outside", cliponaxis=False,
                          textfont=dict(color=theme.INK, size=12),
                          hovertemplate="%{x}<br><b>%{y:,.2f}</b><extra>%{fullData.name}</extra>")
        fig.update_xaxes(title=None)
        fig.update_yaxes(title=None)
        chart(style_fig(fig, 330), key=k)

theme.section("Over time and by phase")
c3, c4 = st.columns(2, gap="medium")
with c3:
    years = pd.concat([run(yearly_q, a, f).assign(player=name_a),
                       run(yearly_q, b, f).assign(player=name_b)])
    if not years.empty:
        chart(line(years, "year", trend_y, color="player", color_map=COLORS, title=trend_title,
                   y_fmt=",.0f"), key="cmp_trend")
with c4:
    phases = pd.concat([run(phase_q, a, f).assign(player=name_a),
                        run(phase_q, b, f).assign(player=name_b)])
    if not phases.empty:
        fig = px.bar(phases, x="phase", y=phase_y, color="player", barmode="group",
                     color_discrete_map=COLORS, text_auto=".1f", title=phase_title,
                     category_orders={"phase": ["powerplay", "middle", "death"]})
        fig.update_traces(marker_line_width=0, textposition="outside", cliponaxis=False,
                          textfont=dict(color=theme.INK, size=12),
                          hovertemplate="%{x}<br><b>%{y:.2f}</b><extra>%{fullData.name}</extra>")
        fig.update_xaxes(title=None)
        fig.update_yaxes(title=None)
        chart(style_fig(fig, 330), key="cmp_phase")

# ---------------------------------------------------------------------------
# ML: predicted next innings
# ---------------------------------------------------------------------------
theme.section("Next-innings forecast", "machine learning")
bundle = get_models()
if bundle is None:
    models_missing_note()
    st.stop()

from src.machine_learning import models as ml  # noqa: E402

c1, c2, _ = st.columns([1, 1, 1])
comp = c1.selectbox("Competition", ["IPL", "T20I", "SMAT"], key=f"ml_comp_{role}",
                    format_func=COMPETITION_LABELS.get)
inn = c2.segmented_control("Innings", [1, 2], default=1, key=f"ml_inn_{role}",
                           format_func=lambda i: "Batting first" if i == 1 else "Chasing") or 1

if role == "bat":
    preds = {}
    for pid_, nm in ((a, name_a), (b, name_b)):
        hist = bundle.bat_history[bundle.bat_history["player_id"] == pid_]
        if hist.empty:
            continue
        usual = int(round(hist["position"].tail(20).median()))
        preds[nm] = (usual, ml.predict_batting(bundle, pid_, comp, inn, positions=[usual]).iloc[0])
    if len(preds) == 2:
        (pa_, ra), (pb_, rb) = preds[name_a], preds[name_b]
        theme.versus(name_a, name_b, [
            {"label": "Expected runs", "a": ra["expected_runs"], "b": rb["expected_runs"], "fmt": ".1f"},
            {"label": "Expected strike rate", "a": ra["expected_sr"], "b": rb["expected_sr"], "fmt": ".1f"},
            {"label": "Last 10 innings avg", "a": ra["form_rpi"], "b": rb["form_rpi"], "fmt": ".1f"},
            {"label": "Career runs per inns", "a": ra["career_rpi"], "b": rb["career_rpi"], "fmt": ".1f"},
            {"label": "Usual position", "a": pa_, "b": pb_, "fmt": ".0f", "neutral": True},
        ])
    m = bundle.metrics.get("batting_runs", {}).get("model", {})
else:
    pa_ = ml.predict_bowling(bundle, a, comp, inn)
    pb_ = ml.predict_bowling(bundle, b, comp, inn)
    if pa_ and pb_:
        theme.versus(name_a, name_b, [
            {"label": "Expected wickets", "a": pa_["expected_wickets"], "b": pb_["expected_wickets"], "fmt": ".2f"},
            {"label": "Expected economy", "a": pa_["expected_economy"], "b": pb_["expected_economy"],
             "fmt": ".2f", "lower_better": True},
            {"label": "Last 10 wkts per inns", "a": pa_["form_wpi"], "b": pb_["form_wpi"], "fmt": ".2f"},
            {"label": "Last 10 economy", "a": pa_["form_econ"], "b": pb_["form_econ"], "fmt": ".2f",
             "lower_better": True},
            {"label": "Career economy", "a": pa_["career_econ"], "b": pb_["career_econ"], "fmt": ".2f",
             "lower_better": True},
        ])
    m = bundle.metrics.get("bowling_economy", {}).get("model", {})

season = m.get("season", {})
st.caption(
    "Expected values, not guarantees: a single T20 innings is highly random. Gradient-boosted "
    "model on career record, recent form, position, competition and the league's current scoring "
    f"level, blended 50/50 with last-10 form. Season-ranking correlation on unseen 2023+ seasons: "
    f"{season.get('spearman', '-')}. Full accuracy figures are on the Model report page.")

with st.expander("Full tables"):
    st.markdown(f"**{name_a}**")
    table(sa, {c: c.replace("_", " ") for c in sa.columns})
    st.markdown(f"**{name_b}**")
    table(sb, {c: c.replace("_", " ") for c in sb.columns})
