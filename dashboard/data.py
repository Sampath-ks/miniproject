"""Data & methodology: where the data comes from, what it covers, what is missing,
and how every statistic on the other pages is defined.

Composition: an editorial reading page. The journey from the source archive
to a figure on screen is one numbered pipeline (the only real sequence on the
site, so the only numbered device); coverage is a chart per competition;
the gaps and definitions are set as a glossary, not a grid of cards."""

import streamlit as st

from src.dashboard import ui
from src.dashboard.blocks import bars_from, fig, figures, masthead
from src.dashboard.common import COMPETITION_LABELS, run, table

meta = run("meta")
ov = run("overview")

masthead("data_mh", ["From every ball", "to every figure."], kicker="Data & methodology", size="l",
         lede="Where the numbers come from, what the database covers and leaves out, and how each "
              "statistic is calculated.",
         facts=[dict(k="Data last updated", v=str(meta.get("downloaded_on", "unknown"))),
                dict(k="Latest match", v=str(meta.get("last_match_date", "-")))])
figures("data_figs", [
    fig("Deliveries", ov["deliveries"], accent=True),
    fig("Matches", ov["matches"]),
    fig("Players", ov["players"], note=f"{ov['indian_players']:,} classed as Indian"),
    fig("Teams", ov.get("teams"))], lead=True)

# ---------------------------------------------------------------- source
ui.block("pipeline", "data_pipe", space="xl",
         head=dict(title=["How a ball", "becomes a figure."],
                   note="Each step is described in full further down this page."),
         steps=[dict(title="Cricsheet archive", fig=str(meta.get("downloaded_on", "unknown")),
                     text="Open ball-by-ball data under the Open Data Commons Attribution License, downloaded on this date."),
                dict(title="One id per player", fig=f"{ov['players']:,} players",
                     text="Every player carries a Cricsheet person id, matched across the IPL, the SMAT and T20Is."),
                dict(title="Ball-by-ball database", fig=f"{ov['deliveries']:,} deliveries",
                     text=f"Matches from {meta.get('first_match_date', '-')} to {meta.get('last_match_date', '-')}."),
                dict(title="Statistics", fig="Totals \u00f7 totals",
                     text="Rates over several innings are never an average of averages. Super overs are excluded."),
                dict(title="Forecasts", fig="Tested season by season",
                     text="Models are trained on earlier seasons only; see the Model report.")])

st.markdown("### Source")
st.markdown(
    f"""
Ball-by-ball data from **[Cricsheet](https://cricsheet.org)**, the open archive of
scorecard-level cricket data (licensed under the Open Data Commons Attribution License).
Every player carries a Cricsheet person id, which is how the same player is matched across
the IPL, the Syed Mushtaq Ali Trophy and T20 internationals.

- Downloaded on: **{meta.get("downloaded_on", "unknown")}**
- Database built: **{meta.get("built_at", "unknown")}**
- Matches from **{meta.get("first_match_date", "-")}** to **{meta.get("last_match_date", "-")}**
- T20 internationals are limited to matches involving India.
""")

# ---------------------------------------------------------------- coverage
cov = run("coverage_by_year")
tot = cov.groupby("year", as_index=False)[["matches", "deliveries"]].sum()
sets = [dict(key="all", label="All", digits=0, unit="matches", axis="year",
             bars=bars_from(tot, "year", "matches", tip=lambda r: f"{int(r.matches):,} matches, {int(r.deliveries):,} deliveries"))]
for code in COMPETITION_LABELS:
    c = cov[cov["competition"] == code]
    if not c.empty:
        sets.append(dict(key=code, label=COMPETITION_LABELS[code], digits=0, unit="matches", axis="year",
                         bars=bars_from(c, "year", "matches",
                                        tip=lambda r: f"{int(r.matches):,} matches, {int(r.deliveries):,} deliveries")))
ui.block("bars", "data_cov", sets=sets, height=280, space="xl",
         head=dict(title=["Coverage."], note="Matches per calendar year. Pick a competition."))

seasons = run("coverage_by_season")
partial = seasons[seasons["partial"]]
partial_list = ", ".join(f"{r.competition} {r.season} ({r.matches} matches)"
                         for r in partial.itertuples()) or "none"
ui.block("notes", "data_gaps", tone="warn", space="l",
         head=dict(title=["Known gaps."], note="Checked against a fresh Cricsheet download on 2026-12-16."),
         items=[dict(b="No matches involving Afghanistan.",
                     text="Cricsheet's men's T20I archive contains no Afghanistan match against any opponent, so every "
                          "India v Afghanistan T20I is missing and India T20I career totals are understated."),
                dict(b="SMAT seasons missing from the source:", text="2016/17 and 2025/26."),
                dict(b="Partial seasons:", text=f"{partial_list}."),
                dict(b="SMAT is not complete in any season.",
                     text="Cricsheet holds a subset of SMAT matches, so match counts per season vary widely. "
                          "Treat SMAT totals as a sample, not a full record."),
                dict(b="Not included:", text="women's matches and other domestic T20 leagues.")])
with st.expander("Seasons in the database"):
    table(seasons.assign(partial=seasons["partial"].map({True: "partial", False: ""})),
          {"competition": "Competition", "season": "Season", "matches": "Matches",
           "first_match": "First match", "last_match": "Last match", "partial": ""},
          height=420)

# ---------------------------------------------------------------- definitions
ui.block("glossary", "data_defs", space="xl",
         head=dict(title=["How statistics", "are calculated."]),
         items=[{"term": t, "def": d} for t, d in [
             ("Balls faced", "Every delivery to the batter except wides. No-balls count as faced."),
             ("Batting average", "Runs \u00f7 dismissals. Not shown when the batter has never been out."),
             ("Strike rate", "Runs \u00f7 balls faced \u00d7 100."),
             ("Dismissal", "Any way of getting out except retired hurt and retired not out. A batter run out at "
                           "the non-striker's end counts as dismissed."),
             ("Legal ball", "Not a wide and not a no-ball. Six legal balls make an over."),
             ("Runs conceded", "Runs off the bat + wides + no-balls. Byes and leg-byes are not charged to the bowler."),
             ("Bowler's wicket", "Bowled, caught, caught and bowled, lbw, stumped, hit wicket. Run outs and "
                                 "retirements are not credited to the bowler."),
             ("Economy", "Runs conceded \u00f7 legal balls \u00d7 6. Overs are never treated as decimals "
                         "(3.4 overs = 22 balls)."),
             ("Bowling average / strike rate", "Runs conceded \u00f7 wickets / legal balls \u00f7 wickets."),
             ("Rates over several innings", "Always totals \u00f7 totals, never an average of averages."),
             ("Super overs", "Stored, but excluded from every statistic."),
             ("Batting position", "The order in which the batter came to the crease in that innings, "
                                  "reconstructed from the deliveries.")]])

st.markdown("### Match phases")
short = run("shortened_matches")
st.markdown(
    f"""
Phases use fixed over numbers: **powerplay** overs 1–6, **middle** 7–15, **death** 16–20.
In shortened (rain-affected) matches the real powerplay is shorter, so phase figures for
those matches are approximate. Affected matches: **{int(short["rain_rule"].sum())}**
decided by a rain rule (D/L or VJD), and **{int(short["short_first_innings"].sum())}**
with a first innings that ended in under 20 overs without being bowled out, out of
{int(short["matches"].sum()):,} matches.
""")
table(short, {"competition": "Competition", "rain_rule": "Rain-rule result",
              "short_first_innings": "Short first innings", "matches": "Matches"})

st.markdown("### Who counts as an Indian player")
st.markdown(
    f"""
Cricsheet records no nationality, and nationality is never guessed from a name. A player is
classed as **Indian** if they played in the **Syed Mushtaq Ali Trophy** (India's domestic
T20) or **for India in a T20I**. That classifies **{ov["indian_players"]:,}** players.

**Limitation:** because the SMAT data starts in 2015/16, an Indian domestic player whose
career ended before then, and who never played a T20I, is not classed as Indian. Turn off
*Indian players only* in the filters to include every player.
""")

st.markdown("### Machine learning")
st.markdown("Model design, evaluation and limitations are on the **Model report** page.")
st.page_link("dashboard/models.py", label="Open the Model report")
