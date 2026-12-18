"""Feature 3 - Player comparison: statistics plus ML next-innings prediction.

Composition: a broadcast split screen. Player A on the left in the accent,
player B on the right in white; every measure is a tug from the centre and
the leader is lit. Below, the same duel by competition and by phase, their
seasons as two lines, and the next-innings forecast with its 80% range."""

import streamlit as st

from src.dashboard import ui
from src.dashboard.blocks import name_lines, num
from src.dashboard.common import (COMPETITION_LABELS, PHASE_LABELS, PHASE_ORDER, current_filters,
                                  empty_note, get_models, models_missing_note, player_name,
                                  player_picker, run, table)

f = current_filters()

with st.container(key="ctl_cmp"):
    c0, c1, c2 = st.columns([0.8, 1, 1], vertical_alignment="bottom")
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
    empty_note("a comparison: pick two different players")
    st.stop()

name_a, name_b = player_name(a), player_name(b)

if role == "bat":
    sa, sb = run("batting_summary", a, f), run("batting_summary", b, f)
    # key, label, lower is better, digits, neutral (context only, never lit)
    metrics = [("innings", "Innings", False, 0, True), ("runs", "Runs", False, 0, False),
               ("average", "Average", False, 2, False), ("strike_rate", "Strike rate", False, 2, False),
               ("fifties", "Fifties", False, 0, False), ("hundreds", "Hundreds", False, 0, False),
               ("boundary_pct", "Boundary %", False, 1, False), ("dot_pct", "Dot ball %", True, 1, False)]
    yearly_q = "batting_by_year"
    trends = [("runs", "Runs", 0), ("average", "Average", 1), ("strike_rate", "Strike rate", 1)]
    comp_rows = [("average", "average", False, 2), ("strike_rate", "strike rate", False, 2)]
    phase_q, phase_y, phase_word, phase_lower = "batting_by_phase", "strike_rate", "Strike rate", False
else:
    sa, sb = run("bowling_summary", a, f), run("bowling_summary", b, f)
    metrics = [("innings", "Innings", False, 0, True), ("wickets", "Wickets", False, 0, False),
               ("economy", "Economy", True, 2, False), ("average", "Average", True, 2, False),
               ("strike_rate", "Balls per wicket", True, 2, False), ("dot_pct", "Dot ball %", False, 1, False),
               ("four_wkt_hauls", "4-wicket hauls", False, 0, False)]
    yearly_q = "bowling_by_year"
    trends = [("wickets", "Wickets", 0), ("economy", "Economy", 2), ("dot_pct", "Dot %", 1)]
    comp_rows = [("wickets", "wickets", False, 0), ("economy", "economy", True, 2)]
    phase_q, phase_y, phase_word, phase_lower = "bowling_by_phase", "economy", "Economy", True

ta = sa[sa["competition"] == "All"]
tb = sb[sb["competition"] == "All"]
if ta.empty or tb.empty:
    empty_note("records for one of the players")
    st.stop()
ta, tb = ta.iloc[0], tb.iloc[0]
side_a = dict(name=name_lines(name_a), id=int(a), role="Player A", note=f"{int(ta['innings'])} innings")
side_b = dict(name=name_lines(name_b), id=int(b), role="Player B", note=f"{int(tb['innings'])} innings")

ui.act(ui.block(
    "versus", f"cmp_vs_{role}", mode="compare", open=True, space="l", a=side_a, b=side_b,
    rows=[dict(label=label, a=num(ta.get(key)), b=num(tb.get(key)), digits=dg, lower=lower, neutral=neutral)
          for key, label, lower, dg, neutral in metrics],
    foot=("The brighter value leads; when the two are within 2% neither is lit. Lower is better for "
          + ("dot ball %." if role == "bat" else "economy, average and balls per wicket.")
          + " Innings is shown for context and is never lit.")))

# ------------------------------------------------ the same duel, split
c1, c2 = st.columns(2, gap="large")
with c1:
    ca = sa[sa["competition"] != "All"].set_index("competition")
    cb = sb[sb["competition"] != "All"].set_index("competition")
    comps = [c for c in COMPETITION_LABELS if c in ca.index or c in cb.index]
    rows = []
    for c in comps:
        for key, word, lower, dg in comp_rows:
            rows.append(dict(label=f"{COMPETITION_LABELS[c]} {word}", digits=dg, lower=lower,
                             a=num(ca[key].get(c)) if c in ca.index else None,
                             b=num(cb[key].get(c)) if c in cb.index else None))
    if rows:
        ui.block("versus", f"cmp_comp_{role}", bare=True, a=side_a, b=side_b, rows=rows, space="l",
                 head=dict(title=["By competition."], note="A blank side means that player has no record there."))
with c2:
    pa = run(phase_q, a, f).set_index("phase")
    pb = run(phase_q, b, f).set_index("phase")
    rows = [dict(label=PHASE_LABELS[p], digits=1 if role == "bat" else 2, lower=phase_lower,
                 a=num(pa[phase_y].get(p)) if p in pa.index else None,
                 b=num(pb[phase_y].get(p)) if p in pb.index else None)
            for p in PHASE_ORDER if p in pa.index or p in pb.index]
    if rows:
        ui.block("versus", f"cmp_phase_{role}", bare=True, a=side_a, b=side_b, rows=rows, space="l",
                 head=dict(title=[f"{phase_word} by phase."],
                           note="Overs 1\u20136, 7\u201315 and 16\u201320." + (" Lower is better." if phase_lower else "")))

ya, yb = run(yearly_q, a, f), run(yearly_q, b, f)
if len(ya) + len(yb) > 2:
    ui.block("lines", f"cmp_years_{role}", space="xl",
             head=dict(title=["Season by season."], note="Hover for both players' figures in a season."),
             sets=[dict(key=key, label=label, digits=dg, series=[
                 dict(name=name_a, role="a", pts=[[int(r.year), num(getattr(r, key))] for r in ya.itertuples()]),
                 dict(name=name_b, role="b", pts=[[int(r.year), num(getattr(r, key))] for r in yb.itertuples()])])
                   for key, label, dg in trends])

# ---------------------------------------------------------------------------
# ML: predicted next innings
# ---------------------------------------------------------------------------
bundle = get_models()
if bundle is None:
    models_missing_note()
    st.stop()

from src.machine_learning import models as ml  # noqa: E402

ui.block("heading", "cmp_ml_head", space="xl",
         head=dict(title=["Next-innings", "forecast."],
                   note="Machine learning. Pick the competition and whether the side bats first or chases."))
with st.container(key="ctl_cmp_ml"):
    c1, c2, _ = st.columns([1, 1.2, 0.8], vertical_alignment="bottom")
    comp = c1.selectbox("Competition", ["IPL", "T20I", "SMAT"], key=f"ml_comp_{role}",
                        format_func=COMPETITION_LABELS.get)
    inn = c2.segmented_control("Innings", [1, 2], default=1, key=f"ml_inn_{role}",
                               format_func=lambda i: "Batting first" if i == 1 else "Chasing") or 1


def _src(target: str) -> str:
    return "model" if bundle.used.get(target, "model") == "model" else "last-10 form"


ranges, range_what, range_digits, fc_rows = [], "", 0, []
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
        fc_rows = [
            dict(label=f"Forecast runs ({_src('batting_runs')})", a=num(ra["forecast_runs"]), b=num(rb["forecast_runs"]), digits=1),
            dict(label=f"Forecast strike rate ({_src('batting_strike_rate')})", a=num(ra["forecast_sr"]),
                 b=num(rb["forecast_sr"]), digits=1),
            dict(label="Last 10 innings avg", a=num(ra["last10_runs"]), b=num(rb["last10_runs"]), digits=1),
            dict(label="Career runs per inns", a=num(ra["career_rpi"]), b=num(rb["career_rpi"]), digits=1),
            dict(label="Usual position", a=pa_, b=pb_, digits=0, neutral=True)]
        ranges = [(name_a, "a", ra["forecast_runs"], ra["runs_low"], ra["runs_high"]),
                  (name_b, "b", rb["forecast_runs"], rb["runs_low"], rb["runs_high"])]
        range_what, range_digits = "runs", 0
else:
    pa_ = ml.predict_bowling(bundle, a, comp, inn)
    pb_ = ml.predict_bowling(bundle, b, comp, inn)
    if pa_ and pb_:
        fc_rows = [
            dict(label=f"Forecast wickets ({_src('bowling_wickets')})", a=num(pa_["forecast_wickets"]),
                 b=num(pb_["forecast_wickets"]), digits=2),
            dict(label=f"Forecast economy ({_src('bowling_economy')})", a=num(pa_["forecast_economy"]),
                 b=num(pb_["forecast_economy"]), digits=2, lower=True),
            dict(label="Last 10 wkts per inns", a=num(pa_["last10_wickets"]), b=num(pb_["last10_wickets"]), digits=2),
            dict(label="Last 10 economy", a=num(pa_["last10_economy"]), b=num(pb_["last10_economy"]), digits=2, lower=True),
            dict(label="Career economy", a=num(pa_["career_econ"]), b=num(pb_["career_econ"]), digits=2, lower=True)]
        ranges = [(name_a, "a", pa_["forecast_economy"], pa_["economy_low"], pa_["economy_high"]),
                  (name_b, "b", pb_["forecast_economy"], pb_["economy_low"], pb_["economy_high"])]
        range_what, range_digits = "economy", 1

if fc_rows:
    ui.block("versus", f"cmp_fc_{role}", bare=True, a=side_a, b=side_b, rows=fc_rows, space="s",
             head=dict(title=[f"{COMPETITION_LABELS[comp]}, {'batting first' if inn == 1 else 'chasing'}."]))

ranges = [r for r in ranges if r[3] is not None and r[4] is not None and r[3] == r[3] and r[4] == r[4]]
if ranges:
    ui.block("range", f"cmp_range_{role}", unit=range_what, digits=range_digits, space="l",
             head=dict(title=[f"Forecast {range_what},", "with its 80% range."],
                       note="The mark is the forecast; the band covers the middle 80% of likely outcomes."),
             rows=[dict(name=nm, role=rl, v=num(v), lo=num(lo), hi=num(hi)) for nm, rl, v, lo, hi in ranges])
st.caption(
    "Forecasts, not guarantees: one T20 innings is very random, which is why the ranges are "
    "wide. Each forecast uses the ML model only where it beat the player's last-10-innings "
    "form when tested season by season; otherwise it shows that form. The Model report page "
    "has the full test results.")

with st.expander("Full tables"):
    st.markdown(f"**{name_a}**")
    table(sa, {c: c.replace("_", " ") for c in sa.columns})
    st.markdown(f"**{name_b}**")
    table(sb, {c: c.replace("_", " ") for c in sb.columns})
