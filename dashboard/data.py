"""Data & methodology: where the data comes from, what it covers, what is missing,
and how every statistic on the other pages is defined."""

import streamlit as st

from src.dashboard import theme
from src.dashboard.common import COMPETITION_COLORS, bar, chart, fmt, metric_row, run, table

theme.page_header(
    "Data & methodology",
    "Where the numbers come from, what the database covers and leaves out, and how each "
    "statistic is calculated.", eyebrow="Reference")

meta = run("meta")
ov = run("overview")

metric_row([
    ("Data last updated", meta.get("downloaded_on", "unknown"),
     f"latest match {meta.get('last_match_date', '-')}"),
    ("Matches", fmt(ov["matches"], 0)),
    ("Deliveries", fmt(ov["deliveries"], 0)),
    ("Players", fmt(ov["players"], 0), f"{ov['indian_players']:,} classed as Indian"),
])

# ---------------------------------------------------------------- source
theme.section("Source")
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
theme.section("Coverage", "matches per calendar year")
cov = run("coverage_by_year")
fig = bar(cov, "year", "matches", color="competition", title="Matches per year",
          color_map=COMPETITION_COLORS, barmode="stack", height=340, labels=False)
fig.update_xaxes(type="linear", dtick=2, automargin=True,
                 range=[cov["year"].min() - 0.7, cov["year"].max() + 0.7])
fig.update_layout(legend_title_text="", margin=dict(l=8, r=24, t=72, b=36))
chart(fig, key="data_cov_year")

seasons = run("coverage_by_season")
partial = seasons[seasons["partial"]]
c1, c2 = st.columns([1.2, 1], gap="large")
with c1:
    st.markdown("**Seasons in the database**")
    table(seasons.assign(partial=seasons["partial"].map({True: "partial", False: ""})),
          {"competition": "Competition", "season": "Season", "matches": "Matches",
           "first_match": "First match", "last_match": "Last match", "partial": ""},
          height=420)
with c2:
    st.markdown("**Known gaps** (checked against a fresh Cricsheet download on 2026-12-16)")
    partial_list = ", ".join(f"{r.competition} {r.season} ({r.matches} matches)"
                             for r in partial.itertuples()) or "none"
    st.markdown(
        f"""
- **No matches involving Afghanistan.** Cricsheet's men's T20I archive contains no
  Afghanistan match against any opponent, so every India v Afghanistan T20I is missing
  and India T20I career totals are understated.
- **SMAT seasons missing from the source:** 2016/17 and 2025/26.
- **Partial seasons:** {partial_list}.
- **SMAT is not complete in any season.** Cricsheet holds a subset of SMAT matches, so
  match counts per season vary widely. Treat SMAT totals as a sample, not a full record.
- Women's matches and other domestic T20 leagues are not included.
""")

# ---------------------------------------------------------------- definitions
theme.section("How statistics are calculated")
st.markdown(
    """
| Statistic | Definition |
|---|---|
| Balls faced | Every delivery to the batter except wides. No-balls count as faced. |
| Batting average | Runs ÷ dismissals. Not shown when the batter has never been out. |
| Strike rate | Runs ÷ balls faced × 100. |
| Dismissal | Any way of getting out except *retired hurt* and *retired not out*. A batter run out at the non-striker's end counts as dismissed. |
| Legal ball | Not a wide and not a no-ball. Six legal balls make an over. |
| Runs conceded | Runs off the bat + wides + no-balls. Byes and leg-byes are not charged to the bowler. |
| Bowler's wicket | Bowled, caught, caught and bowled, lbw, stumped, hit wicket. Run outs and retirements are not credited to the bowler. |
| Economy | Runs conceded ÷ legal balls × 6. Overs are never treated as decimals (3.4 overs = 22 balls). |
| Bowling average / strike rate | Runs conceded ÷ wickets / legal balls ÷ wickets. |
| Rates over several innings | Always totals ÷ totals, never an average of averages. |
| Super overs | Stored, but excluded from every statistic. |
| Batting position | The order in which the batter came to the crease in that innings, reconstructed from the deliveries. |
""")

theme.section("Match phases")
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

theme.section("Who counts as an Indian player")
st.markdown(
    f"""
Cricsheet records no nationality, and nationality is never guessed from a name. A player is
classed as **Indian** if they played in the **Syed Mushtaq Ali Trophy** (India's domestic
T20) or **for India in a T20I**. That classifies **{ov["indian_players"]:,}** players.

**Limitation:** because the SMAT data starts in 2015/16, an Indian domestic player whose
career ended before then, and who never played a T20I, is not classed as Indian. Turn off
*Indian players only* in the sidebar to include every player.
""")

theme.section("Machine learning")
st.markdown("Model design, evaluation and limitations are on the **Model report** page.")
