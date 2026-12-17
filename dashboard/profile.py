"""Player profile: one player's batting, bowling and recent form on one page."""

import pandas as pd
import plotly.express as px
import streamlit as st

from src.analytics import form
from src.dashboard import theme
from src.dashboard.common import (COMPETITION_LABELS, chart, current_filters, empty_note, file_slug,
                                  fmt, metric_row, open_player, player_picker, run, style_fig,
                                  table)

theme.page_header("Player profile",
                  "One player's batting and bowling, and how the last few innings compare "
                  "with the whole record.", eyebrow="Analysis")
f = current_filters()

c_pick, _ = st.columns([1, 2])
with c_pick:
    pid = player_picker("Player", f, role="any", default="V Kohli", key="prof_player")
if pid is None:
    st.stop()

who = run("player_identity", pid)
comps = " · ".join(f"{COMPETITION_LABELS.get(c, c)} {n}" for c, n in who["competitions"].items())
years = f"{(who['first_match'] or '')[:4]}–{(who['last_match'] or '')[:4]}"
meta = [f"{who['matches']} matches ({comps})", years]
if who["last_team"]:
    meta.append(f"latest team {who['last_team']}")
meta.append("classed as Indian" if who["indian"] else "not classed as Indian")
theme.identity(who["name"], " · ".join(meta))
st.caption("Matches and teams are over the whole database; everything below follows the "
           "sidebar filters. Indian = played SMAT or a T20I for India (see Data & methodology).")
WINDOW = st.segmented_control("Recent innings in the charts", [5, 10, 20], default=20,
                              format_func=lambda n: f"Last {n}", key="prof_window") or 20

def _form_chart(values: pd.Series, labels: list, title: str, record: tuple, *,
                fmt_spec: str, key: str) -> None:
    """Last innings as bars in date order, with the whole-record rate as a dashed
    line. ``record`` = (value, description for the note)."""
    record, record_label = record
    d = pd.DataFrame({"inn": range(1, len(values) + 1), "v": values.to_numpy(),
                      "label": labels})
    fig = px.bar(d, x="inn", y="v", title=title, custom_data=["label"])
    fig.update_traces(marker_color=theme.SERIES[0], marker_line_width=0,
                      hovertemplate=f"%{{customdata[0]}}<br><b>%{{y:{fmt_spec}}}</b><extra></extra>")
    if pd.notna(record):
        fig.add_hline(y=record, line=dict(color=theme.INK_2, width=1.5, dash="dash"))
    fig.update_xaxes(title="Innings, oldest to latest", tickmode="array",
                     tickvals=[1, len(d)], ticktext=["oldest", "latest"])
    fig.update_yaxes(title=None)
    chart(style_fig(fig, 300, legend=False), key=key)
    theme.chart_note(f"dashed line = {record_label}", caveat="hover a bar for the match")


def _label_record(df: pd.DataFrame) -> pd.DataFrame:
    """'Whole record' -> 'All 387', so the window column also gives the count."""
    if df.empty:
        return df
    return df.assign(window=df["window"].where(df["window"] != form.RECORD,
                                               f"All {int(df['innings'].iloc[-1])}"))


# ---------------------------------------------------------------- batting
bat = run("batting_summary", pid, f)
bat_all = bat[bat["competition"] == "All"]
has_bat = not bat_all.empty and bat_all["innings"].fillna(0).iloc[0] > 0
bowl = run("bowling_summary", pid, f)
bowl_all = bowl[bowl["competition"] == "All"]
has_bowl = not bowl_all.empty and bowl_all["balls"].fillna(0).iloc[0] > 0

if not has_bat and not has_bowl:
    empty_note("batting or bowling for this player")
    st.stop()

if has_bat:
    t = bat_all.iloc[0]
    theme.section("Batting", f"{int(t['innings'])} innings")
    metric_row([("Runs", int(t["runs"])), ("Average", fmt(t["average"])),
                ("Strike rate", fmt(t["strike_rate"])),
                ("50s / 100s", f"{int(t['fifties'])} / {int(t['hundreds'])}"),
                ("Highest", int(t["highest"]))])
    inns = run("batting_innings", pid, f)
    bf = _label_record(form.batting_form(inns))
    c1, c2 = st.columns([1.1, 1], gap="large")
    with c1:
        last = inns.tail(WINDOW)
        labels = [f"{r.date} v {r.opponent}: {r.runs}{'*' if r.dismissal == 'not out' else ''}"
                  f" ({r.balls} balls)" for r in last.itertuples()]
        rec = bf.iloc[-1]["runs_per_innings"]
        _form_chart(last["runs"], labels, f"Runs, last {len(last)} innings",
                    (rec, f"whole record {rec:.1f} per innings"), fmt_spec=",.0f",
                    key="prof_bat_form")
    with c2:
        st.markdown("**Recent form against the whole record**")
        table(bf, {"window": "Innings", "runs": "Runs",
                   "runs_per_innings": "Runs / inns", "average": "Avg",
                   "strike_rate": "SR", "sr_vs_record": "SR vs record"},
              download=file_slug(who["name"], "batting-form"))
        st.caption("A window appears only when the player has that many innings. "
                   "SR vs record: strike rate minus the whole-record strike rate.")
    if st.button("Full batting record", key="prof_to_bat"):
        open_player("dashboard/batting.py", "bat_player", pid)

if has_bowl:
    t = bowl_all.iloc[0]
    theme.section("Bowling", f"{int(t['innings'])} innings")
    metric_row([("Wickets", int(t["wickets"])), ("Economy", fmt(t["economy"])),
                ("Average", fmt(t["average"])),
                ("Strike rate", fmt(t["strike_rate"]), "balls per wicket"),
                ("Overs", t["overs"])])
    winns = run("bowling_innings", pid, f)
    wf = _label_record(form.bowling_form(winns))
    c1, c2 = st.columns([1.1, 1], gap="large")
    with c1:
        last = winns.tail(WINDOW)
        econ = (last["runs"] * 6 / last["balls"].where(last["balls"] > 0)).round(2)
        labels = [f"{r.date} v {r.opponent}: {r.wickets}/{r.runs} in {r.balls} balls"
                  for r in last.itertuples()]
        rec = wf.iloc[-1]["economy"]
        _form_chart(econ, labels, f"Economy, last {len(last)} innings",
                    (rec, f"whole record {rec:.2f}; lower is better"), fmt_spec=".2f",
                    key="prof_bowl_form")
    with c2:
        st.markdown("**Recent form against the whole record**")
        table(wf, {"window": "Innings", "wickets": "Wkts",
                   "wickets_per_innings": "Wkts / inns", "economy": "Econ",
                   "average": "Avg", "econ_vs_record": "Econ vs record"},
              download=file_slug(who["name"], "bowling-form"))
        st.caption("Econ vs record: economy minus the whole-record economy "
                   "(negative = cheaper than usual).")
    if st.button("Full bowling record", key="prof_to_bowl"):
        open_player("dashboard/bowling.py", "bowl_player", pid)
