"""Player profile: one player's batting, bowling and recent form on one page.

Composition: the player's name as the page's masthead, their career in
oversized figures, a season-by-season timeline that can be narrowed to one
competition, and recent form against the whole record."""

import pandas as pd
import streamlit as st

from src.analytics import form
from src.analytics.queries import Filters
from src.dashboard import ui
from src.dashboard.blocks import bars_from, fig, figures, identity_facts, masthead, name_lines, num
from src.dashboard.common import (COMPETITION_LABELS, current_filters, empty_note, file_slug,
                                  open_player, player_picker, run, table)

f = current_filters()

with st.container(key="ctl_prof", horizontal=True, vertical_alignment="bottom", gap="small"):
    pid = player_picker("Player", f, role="any", default="V Kohli", key="prof_player")
if pid is None:
    st.stop()

who, facts = identity_facts(pid)
comps = [c for c in COMPETITION_LABELS if c in who["competitions"] and c in f.competitions]
masthead("prof_mh", name_lines(who["name"]), kicker="Player profile",
         lede=("Matches, span and teams cover the whole record. Every figure below follows the "
               "filters" + ("" if who["indian"] else "; this player is not classed as Indian, so "
                            "turn off Indian players only to include them") + "."),
         facts=facts, size="xl")

# one competition at a time, or all of them: the figures and the timeline follow
scope = "All"
if len(comps) > 1:
    with st.container(key="ctl_prof_comp"):
        scope = st.segmented_control("Competition", ["All", *comps], default="All", key="prof_comp",
                                     format_func=lambda c: COMPETITION_LABELS.get(c, c)) or "All"
fs = f if scope == "All" else Filters((scope,), f.year_from, f.year_to, f.indian_only)

bat = run("batting_summary", pid, fs)
bat_all = bat[bat["competition"] == "All"]
has_bat = not bat_all.empty and bat_all["innings"].fillna(0).iloc[0] > 0
bowl = run("bowling_summary", pid, fs)
bowl_all = bowl[bowl["competition"] == "All"]
has_bowl = not bowl_all.empty and bowl_all["balls"].fillna(0).iloc[0] > 0

if not has_bat and not has_bowl:
    empty_note("batting or bowling for this player")
    st.stop()

# batting first unless the player is mainly a bowler
bowler_first = has_bowl and (not has_bat or float(bowl_all["innings"].iloc[0]) > 1.5 * float(bat_all["innings"].iloc[0]))


def _batting_figures(lead: bool) -> None:
    t = bat_all.iloc[0]
    figures(f"prof_bat_figs_{'lead' if lead else 'row'}", [
        fig("Runs", t["runs"], note=f"{int(t['innings'])} innings", accent=lead),
        fig("Average", t["average"], 2), fig("Strike rate", t["strike_rate"], 2),
        fig("50s", t["fifties"]), fig("100s", t["hundreds"]), fig("Highest", t["highest"])],
        lead=lead, head=None if lead else dict(title="Batting"), space="" if lead else "l")


def _bowling_figures(lead: bool) -> None:
    t = bowl_all.iloc[0]
    figures(f"prof_bowl_figs_{'lead' if lead else 'row'}", [
        fig("Wickets", t["wickets"], note=f"{int(t['innings'])} innings", accent=lead),
        fig("Economy", t["economy"], 2, unit="per over"), fig("Average", t["average"], 2),
        fig("Strike rate", t["strike_rate"], 2, unit="balls per wicket"),
        fig("4-wicket hauls", t["four_wkt_hauls"]), fig("Overs", None, text=str(t["overs"]))],
        lead=lead, head=None if lead else dict(title="Bowling"), space="" if lead else "l")


if bowler_first:
    _bowling_figures(True)
    if has_bat:
        _batting_figures(False)
else:
    _batting_figures(True)
    if has_bowl:
        _bowling_figures(False)

# ---------------------------------------------------------------- career timeline
sets = []
if has_bat:
    yb = run("batting_by_year", pid, fs)
    if not yb.empty:
        best = int(yb.loc[yb["runs"].idxmax(), "year"])
        sets.append(dict(key="runs", label="Runs", digits=0, unit="runs", axis="year",
                         bars=bars_from(yb, "year", "runs", hl=[best],
                                        tip=lambda r: f"{int(r.runs):,} runs in {int(r.innings)} innings, strike rate {r.strike_rate:.1f}"),
                         foot=f"Best season {best}: {int(yb['runs'].max()):,} runs."))
        sets.append(dict(key="sr", label="Strike rate", digits=1, unit="per 100 balls", axis="year",
                         bars=bars_from(yb, "year", "strike_rate", tip=lambda r: f"strike rate {r.strike_rate:.1f} from {int(r.balls):,} balls"),
                         ref=dict(v=num(bat_all.iloc[0]["strike_rate"]), label=f"Whole span {bat_all.iloc[0]['strike_rate']:.1f}")))
if has_bowl:
    yw = run("bowling_by_year", pid, fs)
    if not yw.empty:
        best = int(yw.loc[yw["wickets"].idxmax(), "year"])
        sets.append(dict(key="wkts", label="Wickets", digits=0, unit="wickets", axis="year",
                         bars=bars_from(yw, "year", "wickets", hl=[best],
                                        tip=lambda r: f"{int(r.wickets)} wickets in {int(r.innings)} innings, economy {r.economy:.2f}"),
                         foot=f"Best season {best}: {int(yw['wickets'].max())} wickets."))
        sets.append(dict(key="econ", label="Economy", digits=2, unit="runs per over", axis="year",
                         bars=bars_from(yw, "year", "economy", tip=lambda r: f"economy {r.economy:.2f} over {r.overs} overs"),
                         ref=dict(v=num(bowl_all.iloc[0]["economy"]), label=f"Whole span {bowl_all.iloc[0]['economy']:.2f}"),
                         foot="Lower is better."))
if bowler_first:
    sets = [s for s in sets if s["key"] in ("wkts", "econ")] + [s for s in sets if s["key"] in ("runs", "sr")]
if sets and max(len(s["bars"]) for s in sets) > 1:
    ui.block("bars", "prof_timeline", sets=sets, height=280, space="xl",
             head=dict(title=["Season by season."],
                       note=f"{'All competitions' if scope == 'All' else COMPETITION_LABELS[scope]}. Hover a season for its figures."))


# ---------------------------------------------------------------- recent form
def _form_sets(values: pd.Series, labels: list[str], record: float, digits: int, unit: str,
               record_label: str) -> list[dict]:
    out = []
    for n in (5, 10, 20):
        if len(values) < n and n != 5:
            continue
        v, lab = values.tail(n), labels[-n:]
        out.append(dict(key=str(n), label=f"Last {n}", digits=digits, unit=unit, axis="cat", labels=n <= 10,
                        bars=[dict(x=i, v=num(x), label=str(i + 1), tip=t) for i, (x, t) in enumerate(zip(v, lab))],
                        ref=dict(v=num(record), label=record_label),
                        foot="Oldest on the left, latest on the right. Hover a bar for the match."))
    return out


if has_bat:
    inns = run("batting_innings", pid, fs)
    bf = form.batting_form(inns)
    if len(inns):
        labels = [f"{r.date} v {r.opponent}: {r.runs}{'*' if r.dismissal == 'not out' else ''} ({r.balls} balls)"
                  for r in inns.itertuples()]
        rec = bf.iloc[-1]["runs_per_innings"]
        ui.block("bars", "prof_bat_form", sets=_form_sets(inns["runs"], labels, rec, 0, "runs",
                                                          f"Whole record {rec:.1f} runs per innings"),
                 set="20" if len(inns) >= 20 else "5", height=240, space="xl",
                 head=dict(title=["Batting form."], note="Runs in each recent innings against the runs per innings of the whole record."))
    with st.expander("Batting form in numbers"):
        table(bf.assign(window=bf["window"].where(bf["window"] != form.RECORD, f"All {int(bf['innings'].iloc[-1]) if len(bf) else 0}")),
              {"window": "Innings", "runs": "Runs", "runs_per_innings": "Runs / inns", "average": "Avg",
               "strike_rate": "SR", "sr_vs_record": "SR vs record"},
              download=file_slug(who["name"], "batting-form"))
        st.caption("A window appears only when the player has that many innings. SR vs record: "
                   "strike rate minus the whole-record strike rate.")
    if st.button("Full batting record", key="prof_to_bat"):
        open_player("dashboard/batting.py", "bat_player", pid)

if has_bowl:
    winns = run("bowling_innings", pid, fs)
    wf = form.bowling_form(winns)
    if len(winns):
        econ = (winns["runs"] * 6 / winns["balls"].where(winns["balls"] > 0)).round(2)
        labels = [f"{r.date} v {r.opponent}: {r.wickets}/{r.runs} in {r.balls} balls" for r in winns.itertuples()]
        rec = wf.iloc[-1]["economy"]
        ui.block("bars", "prof_bowl_form", sets=_form_sets(econ, labels, rec, 2, "per over",
                                                           f"Whole record {rec:.2f} per over"),
                 set="20" if len(winns) >= 20 else "5", height=240, space="xl",
                 head=dict(title=["Bowling form."], note="Economy in each recent innings against the whole record. Lower is better."))
    with st.expander("Bowling form in numbers"):
        table(wf.assign(window=wf["window"].where(wf["window"] != form.RECORD, f"All {int(wf['innings'].iloc[-1]) if len(wf) else 0}")),
              {"window": "Innings", "wickets": "Wkts", "wickets_per_innings": "Wkts / inns", "economy": "Econ",
               "average": "Avg", "econ_vs_record": "Econ vs record"},
              download=file_slug(who["name"], "bowling-form"))
        st.caption("Econ vs record: economy minus the whole-record economy (negative = cheaper than usual).")
    if st.button("Full bowling record", key="prof_to_bowl"):
        open_player("dashboard/bowling.py", "bowl_player", pid)
