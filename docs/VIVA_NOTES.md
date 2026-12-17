# Viva notes: Cricket Performance Analytics

Notes for presenting and defending the project. Every number here comes from the project's own
results (README, Model report and Data & methodology pages, `PROJECT_PROGRESS.md`).

---

## 1. Two-minute summary

- **Problem:** an Indian T20 player's record is split across the IPL, domestic SMAT and India
  T20Is, in thousands of files in two formats. There is no single, consistent view of a player.
- **What we built:** a pipeline that reads Cricsheet ball-by-ball data, resolves every player to
  one identity, applies cricket's scoring rules, and builds one SQLite database (552,376 deliveries,
  2,360 matches, 2,738 players). A Streamlit dashboard with 11 pages sits on top of it.
- **Analysis:** batting, bowling, player comparison, batter vs bowler, match phases, batting
  position, recent form, a player explorer and heatmaps, all filterable by competition and season.
- **Machine learning:** next-innings forecasts (runs, strike rate, wickets, economy), tested season
  by season against simple baselines, with calibrated 80% ranges where they work.
- **Honesty:** source gaps are shown on the Data & methodology page, small samples are never
  presented as reliable, and a model that failed its test (best batting position) is reported but
  not used.

## 2. Demo route (about 5 minutes)

1. **Overview**: the scale of the data; type a player into *Find a player*, open the profile.
2. **Player profile**: identity across competitions; last 5 / 10 / 20 innings against the whole
   record (the dashed line is the career rate).
3. **Player comparison**: Kohli v Rohit. The brighter value leads; within 2% neither is lit. Scroll
   to the forecast and its 80% range.
4. **Batter vs bowler → Match-up grid**: orange = batter scores faster than the grid's overall
   rate, blue = slower, empty = too few balls.
5. **Match phases**: season x phase grid (seasons down the side, so it also works on a phone).
6. **Model report**: the decision table, then the "limits of this test" note.
7. **Data & methodology**: what is missing and why (Afghanistan, SMAT seasons).

## 3. Numbers to remember

| | |
|---|---|
| Matches | 2,360 (IPL 1,243 · SMAT 828 · India T20I 289) |
| Deliveries | 552,376 |
| Players / classed as Indian | 2,738 / 1,802 |
| Tests | 167 (pytest), run on Python 3.10 and 3.14 in CI |
| Forecast test | 7 seasons (2020-2026), rolling origin |
| Runs per innings, pre-season error | model 6.35 · last-10 form 7.69 · career 6.60 |
| Economy, pre-season error | model 1.05 · last-10 form 1.25 · career 1.19 |
| 80% range coverage | runs 78.8% · economy 78.4% (target 80% ± 5) |
| Best-position model | 31% correct v 42% "usual position" v 37% random: not used |

## 4. Likely questions and answers

**Where does the data come from, and can you use it?**
Cricsheet, free ball-by-ball data under the Open Data Commons Attribution licence. We credit it on
every page and in the README.

**How do you know your numbers are right?**
Three ways. The cricket rules are unit-tested on small synthetic matches. Whole-pipeline tests
compare against published scorecards: Kohli's 2016 IPL season (973 runs, 640 balls, average 81.08,
strike rate 152.03, 4 hundreds), McCullum's 158* off 73 in the first IPL match, and Rohit's 118
off 43 at Indore all match exactly. And every data refresh is compared with the previous database:
no match may disappear and no player's totals may change over the matches both contain.

**How do you match the same player across competitions?**
By Cricsheet's person id, which every registered player carries. We never match by name: 20 people
without an id are kept separate and flagged (19 of them only ever appear as fielders).

**How do you decide who is Indian?**
Cricsheet records no nationality, so we use a rule: a player who played SMAT (India's domestic T20)
or played a T20I for India. Its limit: an Indian domestic player who retired before the SMAT data
starts (2015/16) and never played a T20I is not counted. We do not guess nationality from names.

**What are the gaps in the data?**
No match involving Afghanistan exists in Cricsheet's T20I archive, so India v Afghanistan games
(e.g. Kohli's 122*) are missing and India T20I totals are understated. SMAT is incomplete in every
season (2016/17 and 2025/26 absent). We show this on the dashboard instead of patching it by hand.

**Why is batting average runs ÷ dismissals and not the average of innings?**
That is the official definition; it also handles not-outs. We always divide totals by totals,
never average averages, so a 5-ball innings does not count the same as a 60-ball one.

**What counts as a ball faced, and what about run outs?**
Wides are not balls faced; no-balls are. A run out is a dismissal for the batter (even at the
non-striker's end) but not a wicket for the bowler. We found and fixed a bug where non-striker
run outs were missed in the phase figures (about 4% of dismissals).

**How does the forecast work?**
Gradient-boosted trees using only information from before the innings: smoothed career figures,
last-10 form, batting position, competition, batting first or chasing, and how high scoring the
league has been recently. Runs and economy are modelled relative to that scoring level. The output
is blended 50/50 with last-10 form.

**How did you test it without cheating?**
Rolling origin: to test 2023, train only on seasons up to 2022, and so on for each season from
2020 to 2026. Every feature uses only earlier innings, and tests check that (including that
same-day matches are not used). We compare against simple baselines because a model is only useful
if it beats them.

**Why "pre-season" error?**
Late in a season, "last-10 innings" is made of that season's own innings, so averaging every
in-season forecast flatters short form windows. The forecast made before a player's first innings
of the season is a fair test of every method. We changed to this metric during the project and
documented why.

**Is the model actually good?**
It beats last-10 form on all four targets in all seven test seasons, and beats the career average
for runs and economy. It does not beat the career average for strike rate or wickets. One T20
innings is very random, so the errors stay large; that is why we show ranges.

**What is the 80% range?**
A band that should contain the actual result about 80% of the time. It is learned from how far
the previous season's forecasts were off, then checked on the next season: runs 78.8%, economy
78.4%. Wickets came out at 87.3%, outside our ±5-point tolerance, so we do not show it.

**What would you do differently, or what is the biggest weakness?**
The test seasons were seen while designing the model, so the scores are somewhat optimistic. We
locked the design on 16 December 2026, so the next season will be a true holdout. Head-to-head and
batting-position figures describe the past and do not adjust for opposition, venue or situation.

**Why not predict the best batting position?**
We tried. A model learning which batting styles suit which positions picked the right position
only 31% of the time, worse than simply "the position they usually bat at" (42%). We report that
result and show the historical best position instead.

**Why Streamlit and SQLite?**
The project is analysis, not a large multi-user system. SQLite is a single file that ships with the
app (20 MB compressed) and answers every query within about a second (then cached); Streamlit lets the analysis be
the product and is hosted free on Streamlit Community Cloud.

**How do you keep it up to date?**
`scripts/refresh.py` downloads the latest archives, builds a new database beside the old one,
checks it, compares it with the current one, retrains and re-evaluates. Only if every step passes
and we ask for it does it swap the new files in, keeping backups.

**How is it tested and kept working?**
167 automated tests and a linter, run by GitHub Actions on every push on Python 3.10 and 3.14 (the
hosted version). The tests also cover colour contrast for accessibility and every dashboard page.

## 5. If something goes wrong in the demo

- **First load is slow:** the hosted app may be waking up; later pages are cached and fast.
- **A chart is empty:** check the sidebar filters (competitions, seasons, Indian players only).
- **A player is missing from a picker:** turn off *Indian players only* (overseas players).
- **Forecast section says "last-10 form":** that is the decision rule working, not an error.
