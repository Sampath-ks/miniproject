# Cricket Performance Analytics

Ball-by-ball T20 data from the **IPL**, the **Syed Mushtaq Ali Trophy (SMAT)** and **India men's
T20 internationals**, built into one database and explored through a Streamlit dashboard, with
tested machine-learning forecasts of a player's next innings.

Live app: <https://cricket-performance.streamlit.app> · Data: [Cricsheet](https://cricsheet.org)
(ODC-By) · College mini project.

---

## 1. The problem

A player's T20 record is spread over three competitions and thousands of files in two different
Cricsheet formats. Simple questions are hard to answer from it:

- How does a player do for India compared with the IPL or domestic SMAT?
- Who scores fastest in the powerplay, the middle overs or at the death?
- How does a particular batter fare against a particular bowler?
- Where in the order has a batter done best?
- Is a player in form, and what is a sensible expectation for the next innings?

This project gives every player **one identity and one consistent set of statistics** across the
three competitions, and states plainly where the data is incomplete.

## 2. What the dashboard offers

| Page | What it shows |
|---|---|
| Overview | Dataset scale, player search, top run-scorers and wicket-takers, coverage |
| Player profile | One player's batting and bowling, and the last 5 / 10 / 20 innings against the whole record |
| Batting | By competition and season, how innings end, score distribution, every innings; leaderboard |
| Bowling | By competition and season, how wickets come, best figures, every innings; leaderboard |
| Player comparison | Two batters or bowlers side by side, with next-innings forecasts and 80% ranges |
| Batter vs bowler | Head-to-head record; a player's best and worst match-ups; a batters x bowlers grid |
| Match phases | Powerplay / middle / death for a player, a season x phase grid; phase leaderboards |
| Batting position | Average, strike rate and impact per position; best historical position |
| Player explorer | Every qualifying player on any two measures, with medians |
| Model report | How the forecasts were tested season by season, and when the model is used |
| Data & methodology | Source, coverage, known gaps and how every statistic is calculated |

The sidebar filters (competitions, seasons, Indian players only) apply to every page, and every
main table has a **Download CSV** button.

---

## 3. Architecture

```mermaid
flowchart LR
  subgraph Offline["Offline: scripts/refresh.py (or the individual scripts)"]
    A["Cricsheet archives<br/>IPL, SMAT, T20I"] --> B["src/ingestion<br/>read both CSV formats,<br/>validate each match"]
    B --> C["src/preprocessing<br/>team names"]
    C --> D["src/database/build.py + stats.py<br/>src/cricket_rules"]
    D --> E[("SQLite<br/>cricket.db")]
    E --> F["src/machine_learning<br/>features, models,<br/>rolling evaluation, intervals"]
    F --> G[["performance.joblib"]]
    E --> H["scripts/package_for_deploy.py"]
    G --> H
    H --> I[["deploy/<br/>cricket.db.gz + model"]]
  end
  subgraph App["Streamlit app: app.py"]
    I --> J["src/dashboard/bootstrap.py<br/>unpack on first start"]
    J --> K["src/analytics<br/>queries, form, grids"]
    K --> L["src/dashboard<br/>common, theme"]
    L --> M["dashboard/*.py<br/>11 pages"]
  end
```

- **Ingestion** reads Cricsheet's per-match CSV format and its older single-file format, and keeps
  only T20Is involving India.
- **The database** has 11 tables: `competitions`, `teams`, `players`, `matches`, `match_players`,
  `innings`, `deliveries`, `batting_stats`, `bowling_stats`, `player_performance`, and `meta`
  (download date, build time, data range).
- **The app** never writes to the database; it opens a read-only connection per uncached query.
- **Stack:** Python, pandas, NumPy, SQLite, scikit-learn, Streamlit, Plotly. Hosted on Streamlit
  Community Cloud (free).

```
app.py                     Streamlit entry point and navigation
dashboard/                 one file per page
src/
  config.py                paths (overridable with environment variables)
  ingestion/               Cricsheet readers, source definitions, match validation
  preprocessing/           team-name standardisation
  cricket_rules/rules.py   legal balls, bowler wickets, not-out kinds, phases
  database/                schema, build, per-innings batting and bowling statistics
  analytics/               dashboard queries, recent form, heatmap grids
  machine_learning/        features, models, rolling evaluation, intervals, position experiment
  dashboard/               shared helpers, design tokens and CSS, deploy bootstrap
scripts/                   refresh, build, train, compare, package
tests/                     pytest suite (167 tests)
deploy/                    compressed database and model for the hosted app
```

---

## 4. Data

Source: [Cricsheet downloads](https://cricsheet.org/downloads/), the `csv2` archives for the IPL,
the Syed Mushtaq Ali Trophy and men's T20Is. Last downloaded **16 December 2026**; a refresh on
17 December found nothing new.

| Competition | Matches | From | To |
|---|---|---|---|
| IPL | 1,243 | 18 Apr 2008 | 31 May 2026 |
| SMAT | 828 | 2 Jan 2016 | 6 Dec 2026 |
| India T20Is | 289 | 1 Dec 2006 | 1 Nov 2026 |

That is 552,376 deliveries, 2,738 players and 1,802 players classed as Indian.

**Gaps in the source (not fixed by hand):**

- **No Afghanistan matches.** Cricsheet's T20I archive has no match involving Afghanistan, so every
  India v Afghanistan T20I is missing (for example Kohli's 122* in the 2022 Asia Cup), and India
  T20I career totals are lower than official figures.
- **SMAT is incomplete in every season.** 2016/17 and 2025/26 are absent and 2024/25 has 8 matches.
  Treat SMAT totals as a sample, not a full record.
- **Unidentified people.** 20 people have no Cricsheet id and are kept as separate, flagged
  players; 19 appear only as fielders. Identities are never guessed from names.

The Data & methodology page lists coverage by season and flags partial seasons automatically.

---

## 5. How the statistics are calculated

All rates are **totals divided by totals** (never an average of averages). The rules live in
`src/cricket_rules/rules.py` and are listed on the Data & methodology page.

| Statistic | Definition |
|---|---|
| Balls faced | Every delivery except wides (no-balls count as faced) |
| Batting average | Runs ÷ dismissals; not shown when the batter has never been out |
| Strike rate | Runs ÷ balls faced × 100 |
| Dismissal | Any way out except retired hurt and retired not out; a run out at the non-striker's end counts |
| Economy | Runs conceded ÷ legal balls × 6 (byes and leg-byes are not charged to the bowler) |
| Bowler's wicket | Bowled, caught, caught and bowled, lbw, stumped, hit wicket (not run outs) |
| Phases | Powerplay overs 1-6, middle 7-15, death 16-20; super overs excluded |
| Indian player | Played SMAT, or played a T20I for India (Cricsheet records no nationality) |
| Batting position | Order of arrival at the crease, reconstructed from the deliveries |
| Impact (batting position page) | Average × strike rate ÷ 100 |

**Small samples are never coloured as if they were reliable:** heatmap cells need 30 balls
(season x phase) or a chosen minimum (match-up grid); recent-form windows appear only when the
player has that many innings; a scorecard difference under 2% is not called a lead.

**Checked against published scorecards** (`tests/test_known_scorecards.py`): Kohli's IPL 2016
(16 innings, 973 runs, 640 balls, average 81.08, strike rate 152.03, 4 hundreds), McCullum's 158*
off 73 balls in the first IPL match, and Rohit Sharma's 118 off 43 balls at Indore in 2017 all
match exactly.

---

## 6. Machine learning

### Next-innings forecasts (Player comparison page)

Gradient-boosted trees (`HistGradientBoostingRegressor`) forecast a batter's runs and strike rate,
and a bowler's wickets and economy, in the next innings. Features use **only earlier innings**:
smoothed career figures, last-10 form, batting position, competition, batting first or chasing,
and the league's recent scoring level. Runs and economy are modelled relative to that scoring
level, so rising T20 scores do not bias the model. The output is blended 50/50 with last-10 form.

**Testing (rolling origin).** For each season from 2020 to 2026, everything is fitted on earlier
seasons only and scored on that season, against baselines: league average, career average, raw
last-5 and last-10 form, smoothed last-10 form, and the model without the blend. The decision
metric is the **pre-season error**: the forecast made before a player's first innings of a season
against that season's actual average. (Averaging every in-season forecast instead favours short
form windows, because late in a season they are made of that season's own innings.)

Pooled over 2020-2026 (lower is better):

| Target | ML model | Raw last-10 form | Career average |
|---|---|---|---|
| Runs per innings | 6.35 | 7.69 | 6.60 |
| Strike rate | 20.3 | 24.3 | 20.0 |
| Wickets per innings | 0.318 | 0.398 | 0.318 |
| Economy | 1.05 | 1.25 | 1.19 |

- **Decision rule:** the dashboard uses the model for a target only if it beats raw last-10 form;
  otherwise it shows last-10 form and says so. The model wins on all four targets in all seven
  seasons. It beats the career average for runs and economy, but not for strike rate or wickets.
- **80% ranges** (runs and economy) are calibrated on the previous season and checked on the next:
  78.8% and 78.4% coverage. Wickets get no range (87.3% coverage, outside the ±5-point tolerance:
  most innings are 0 or 1 wicket). Strike rate gets none (3 balls can mean 0 or 200).
- **Caveat:** the test seasons were looked at while the model was being designed, so these scores
  are somewhat optimistic. The design was locked on 16 December 2026; the first season added after
  that will be a true holdout.

### Best batting position (tested, not used)

A style-based model was tested on 241 held-out players. It picked their actual best position 31%
of the time, against 42% for "the position they bat at most" and 37% for a random choice. It does
not beat simple baselines, so the dashboard shows the historical best position instead and reports
this result on the Model report page.

---

## 7. Limitations

- The source gaps in section 4 (Afghanistan, SMAT) understate some careers.
- "Indian player" is a rule, not a nationality: an Indian domestic player whose career ended
  before SMAT data starts (2015/16) and who never played a T20I is not classed as Indian.
- Phases use fixed over numbers, so in rain-shortened matches (39 decided by a rain rule, 65 with a
  short first innings) phase figures are approximate.
- Head-to-head and position figures describe what happened. Batters are not sent in at random,
  and opposition, venue and match situation are not modelled.
- One T20 innings is very random; forecasts are expectations with wide ranges, not predictions of
  a score.

---

## 8. Running it

### Setup (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt   # the app + pytest + ruff
streamlit run app.py                            # http://localhost:8501
```

A fresh clone runs straight away: on first start the app unpacks `deploy/cricket.db.gz` (20 MB)
and the model into `data/processed/`.

### Rebuilding from raw data

```powershell
python scripts/refresh.py                       # download, build, check, compare, train: changes nothing in use
python scripts/refresh.py --promote             # back up, then swap the new data and model in
python scripts/refresh.py --promote --package   # also update deploy/ (then commit and push it)
```

The refresh works in `data/refresh/<date>/`. Unsafe file paths in the downloaded archives are
refused. The candidate database must pass integrity and foreign-key checks, and the comparison
with the current database must show no removed match and no changed player total. Any failure
stops the run with the working copy untouched. The database and the model are each swapped with
one atomic rename, and backups are kept (`*_<date>.bak`, `data/raw_archive_<date>/`).

The single steps are also available: `scripts/load_raw.py` (data-quality report),
`scripts/build_database.py`, `scripts/train_models.py` (about 2 minutes),
`scripts/compare_databases.py` and `scripts/package_for_deploy.py`.

### Tests, lint and CI

```powershell
python -m pytest -q
ruff check .
```

The suite covers the cricket rules, both file formats, the database build, every statistic
(including zero-ball, zero-dismissal and empty-filter cases), the published scorecards above, ML
leakage and evaluation, interval calibration, the saved model, the refresh pipeline (including
that a failed run changes nothing), chart defects, colour contrast and every dashboard page.
GitHub Actions (`.github/workflows/ci.yml`) runs lint and tests on every push and pull request on
Python 3.10 and 3.14. The real database is not in git, so tests that need it skip in CI.

### Deploying (Streamlit Community Cloud)

1. Sign in at [share.streamlit.io](https://share.streamlit.io) with GitHub.
2. **Create app**: repository `Sampath-ks/miniproject`, branch `main`, main file `app.py`.
3. **Advanced settings**: Python **3.14** (the version the live app runs; `requirements.txt`
   picks the matching numpy). Local development uses Python 3.10.
4. **Deploy.** A push to `main` redeploys the app.

If the saved model cannot be loaded on the server, the app retrains it from the database once
(a few minutes).

---

Data © Cricsheet, used under the Open Data Commons Attribution License (ODC-By).
