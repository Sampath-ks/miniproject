# Cricket Performance Analytics System

A data-science mini project that turns raw ball-by-ball T20 data from **IPL**, **Syed Mushtaq Ali Trophy (SMAT)** and **India Men's T20 Internationals** into one unified database, and uses it to analyse the performance of Indian male T20 cricketers.

---

## 1. What problem are we solving?

A player's T20 record is scattered across competitions — IPL, domestic SMAT and India T20Is — stored in thousands of separate CSV files with different formats and naming. Answering simple questions is hard:

- How does a player perform for India compared with the IPL or SMAT?
- Who performs best in the powerplay, middle overs or death overs?
- How does a particular batter fare against a particular bowler?
- Which batting position suits a player best?

This project builds **one unified player identity and one consistent set of statistics** across all three competitions.

## 2. Who does it help?

| User | How it helps |
|---|---|
| Selectors & team analysts | Compare domestic, franchise and international form; decide batting positions |
| Coaches | Study match-ups and phase-wise strengths and weaknesses |
| Fantasy cricket players | Form and match-up data before picking a team |
| Fans & journalists | Reliable stats in one place |

## 3. Features (mini project scope)

1. **Batting analysis** — runs, average, strike rate, boundaries, dismissals
2. **Bowling analysis** — wickets, economy, average, strike rate
3. **Player comparison** — side-by-side stats (+ ML performance prediction if feasible)
4. **Batter vs bowler** — head-to-head match-ups
5. **Match phase analysis** — powerplay / middle overs / death overs
6. **Best batting position** — historical analysis (+ ML prediction if feasible)

---

## 4. Architecture

```mermaid
flowchart TD
  A[Raw Cricsheet CSVs: IPL, SMAT, T20I] --> B[Python pipeline: clean, standardise, resolve player identities, validate]
  B --> C[Unified database: 10 tables]
  C --> D[Statistics & analytics]
  D --> E[Streamlit dashboard]
  C -. later .-> F[FastAPI backend]
  F -. later .-> G[React web app / PWA]
```

**Database tables:** `competitions`, `teams`, `players`, `matches`, `match_players`, `innings`, `deliveries`, `batting_stats`, `bowling_stats`, `player_performance`.

**Tech stack:** Python, Pandas, NumPy, SQLite / DuckDB, Streamlit + Plotly (mini project). FastAPI + React is planned for a later stage.

---

## 5. Dataset

Data comes from [Cricsheet](https://cricsheet.org/downloads/) (free, ball-by-ball). **Raw data is not committed to Git** (see `.gitignore`) — download it and place it like this:

```
data/raw/
├── IPL/                 # 1,243 matches — <id>.csv + <id>_info.csv
├── SMAT/                #   695 matches — <id>.csv + <id>_info.csv
├── T20_MENS/            # 3,646 matches — older single-file format (all countries; India matches are filtered)
└── T20_MENS_WORLDCUP/   #   230 matches — all already contained in T20_MENS (deduplicated by match_id)
```

Notes:
- `all_matches.csv` files are merged copies of the per-match files and are ignored.
- `T20_MENS` uses Cricsheet's older CSV layout (`info,...` and `ball,...` rows in one file) and needs its own reader.
- Processed output goes to `data/processed/`.

---

## 6. Project structure

```
app.py                  Streamlit dashboard
src/
  config.py             Configuration & path resolution
  ingestion/            Reading raw files
  preprocessing/        Cleaning & standardisation
  database/             Schema & loading
  cricket_rules/        Cricket rules (legal balls, bowler wickets, phases)
  features/             Derived features
  analytics/            Statistics for the six features
  machine_learning/     Optional prediction models
scripts/                Command-line tools
tests/                  pytest suite
data/raw, data/processed, reports/
```

---

## 7. Setup (Windows PowerShell)

```powershell
cd D:\coding\mini_project
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt   # app + pytest + ruff
Copy-Item .env.example .env      # set CRICKET_DATA_DIR=data/raw
```

Read all raw files and write a data-quality report (`reports/load_report.json`):

```powershell
python scripts/load_raw.py
```

Current result: 2,224 matches (IPL 1,243 / SMAT 695 / India T20I 286), about 520k deliveries, 2,435 players, 0 read errors.

Build the SQLite database (`data/processed/cricket.db`, about 90 seconds, safe to re-run):

```powershell
python scripts/build_database.py
```

| Table | Rows |
|---|---|
| competitions | 3 |
| teams | 73 |
| players | 2,447 |
| matches | 2,224 |
| match_players | 49,628 |
| innings | 4,484 |
| deliveries | 520,625 |
| batting_stats | 34,299 |
| bowling_stats | 26,275 |
| player_performance | 2,436 |

Rules applied (`src/cricket_rules/rules.py`): wides are not balls faced; wides and no-balls are not legal balls; byes and leg-byes are not charged to the bowler; run outs, retirements and obstructing the field are not bowler wickets; retired hurt is not out; super-over innings are kept in `deliveries` but excluded from player stats. Phases: powerplay overs 1-6, middle 7-15, death 16-20.

Spot checks against official records: IPL career wickets to 2025 (Chahal 221, Bhuvneshwar 198, Narine 192) and Kohli's IPL 2016 (973 runs) match exactly.

### Dashboard

`streamlit run app.py` opens a multi-page dashboard (needs the database built first). The sidebar filters (competitions, season range, Indian players only) apply to every page.

| Page | What it shows |
|---|---|
| Overview | Dataset scale, player search, top run-scorers and wicket-takers, coverage |
| Player profile | One player's batting and bowling, and the last 5 / 10 / 20 innings against the whole record |
| Batting | By competition and season, how innings end, score distribution, every innings; leaderboard |
| Bowling | By competition and season, how wickets come, best figures, every innings; leaderboard |
| Player comparison | Two batters or bowlers side by side, with next-innings forecasts and 80% ranges |
| Batter vs bowler | Head-to-head record; a player's best and worst match-ups; a batters x bowlers grid |
| Match phases | Powerplay / middle / death for a player, a season x phase grid; phase leaderboards |
| Batting position | Average, strike rate and impact (avg x SR / 100) per position; best historical position |
| Player explorer | Every qualifying player on any two measures, with medians |
| Model report | How the forecasts were tested season by season, and when the model is used |
| Data & methodology | Source, coverage, known gaps and how every statistic is calculated |

Every main table has a **Download CSV** button that exports exactly the columns shown.

"Indian players" = anyone who played SMAT or represented India in a T20I. Queries live in `src/analytics/queries.py`; pages in `dashboard/`.

### Machine learning

Train after building the database (about 3 minutes); writes `data/processed/models/performance.joblib` and `reports/ml_report.json`:

```powershell
python scripts/train_models.py
```

**Next-innings forecasts (used on the Player comparison page).** Gradient-boosted trees forecast a player's runs and strike rate (batters) or wickets and economy (bowlers) in their next innings. Features use only earlier innings: smoothed career averages, last-10 form, batting position, competition, batting first/chasing and the league's recent scoring level. Runs and economy are modelled relative to that scoring level, so rising T20 scores do not bias the model. The output is blended 50/50 with last-10 form.

**How it is tested.** Rolling origin: for each season from 2020 to 2026, everything is fitted on earlier seasons only and scored on that season, against six baselines (league average, career average, raw last-5 and last-10 form, smoothed last-10 form, the model without the blend). The headline measure is the *pre-season* error: the forecast made before a player's first innings of a season, against that season's actual average. (Averaging every in-season forecast instead favours short form windows, because late in a season they consist of that season's own innings; see the Model report page.)

Pooled over 2020-2026, pre-season error (lower is better):

| Target | ML model | Raw last-10 form | Career average |
|---|---|---|---|
| Runs per innings | 6.35 | 7.69 | 6.60 |
| Strike rate | 20.3 | 24.3 | 20.0 |
| Wickets per innings | 0.318 | 0.398 | 0.318 |
| Economy | 1.05 | 1.25 | 1.19 |

The model beats raw last-10 form on all four targets in every one of the seven test seasons, so the dashboard uses it for all four. It beats the career average for runs and economy, but not for strike rate or wickets. Runs and economy forecasts come with an 80% range, calibrated on the previous season and checked on the next (78.8% and 78.4% coverage). Wickets have no range: with mostly 0 or 1 wickets per innings, no range lands near 80%. The test seasons were looked at during development, so these scores are somewhat optimistic; the modelling choices were locked on 2026-12-16, and the next season added will be the first true holdout. Numbers are from the 2026-12-16 data; the Model report page always shows the current ones.

**Best batting position (tested, not used).** A style-based model (strike rate, boundary %, dot %, six share, balls per dismissal → relative impact at each position) was evaluated on 229 held-out players. It picked their actual best position 30% of the time, against 41.5% for "the position they bat at most" and 37% for random choice. Because it does not beat simple baselines, the dashboard uses the historical recommendation and reports this result on the Model report page.

### Deploying online (Streamlit Community Cloud)

The raw data is not in the repository, so `deploy/` holds a gzip-compressed copy of the database (20 MB) and the trained model. On first start the app unpacks them into `data/processed/` (a few seconds). If the model cannot be loaded on the server, the app retrains it from the database once (a few minutes).

1. Sign in at [share.streamlit.io](https://share.streamlit.io) with GitHub.
2. **Create app** → repository `Sampath-ks/miniproject`, branch `main`, main file `app.py`.
3. **Advanced settings** → Python **3.14** (the live app runs 3.14; `requirements.txt` picks the
   right numpy for it). Local development uses Python 3.10; CI tests both versions.
4. **Deploy.**

After rebuilding the database or retraining, refresh the deploy copies and commit them:

```powershell
python scripts/package_for_deploy.py
```

### Refreshing the data

`scripts/refresh.py` runs the whole update in `data/refresh/<date>/`: download the three Cricsheet
archives (with checksums), unpack them (unsafe file paths are refused), build a candidate
database, check it (integrity, foreign keys, no empty table or competition), compare it with the
current database (no match may disappear and no player total may change over matches both
share), then train and evaluate the models. If any step fails it stops and nothing in use changes.

```powershell
python scripts/refresh.py                       # build and check a candidate only
python scripts/refresh.py --promote             # back up, then swap the candidate in
python scripts/refresh.py --promote --package   # also update deploy/ (commit and push yourself)
```

The database and the model are each swapped with a single atomic rename, so the running app sees
the old file or the new one, never a half-written one. Backups are kept as `*_<date>.bak`, and the
previous raw data as `data/raw_archive_<date>/`.

### Tests, lint and CI

```powershell
python -m pytest -q
ruff check .
streamlit run app.py             # opens http://localhost:8501
```

GitHub Actions (`.github/workflows/ci.yml`) runs `ruff check` and `pytest` on every push and pull
request, on Python 3.10 and 3.14. The real database is not in git: tests build small synthetic
databases, and the page smoke tests skip when `data/processed/cricket.db` is absent. Data refresh
and training are never run in CI.

---

## 8. Roadmap

| # | Task | Status |
|---|---|---|
| 1 | Requirements & data sources | Done |
| 2 | Collect and organise datasets | Done |
| 3 | Project skeleton, config, tests, Phase-1 dashboard | Done |
| 4 | CSV ingestion (modern + legacy Cricsheet formats) | Done |
| 5 | Cleaning, standardisation, player identity resolution | Done |
| 6 | Build and populate the 10-table database | Done |
| 7 | Batting / bowling stats + validation | Done |
| 8 | Streamlit dashboard for the six features | Done |
| 9 | ML experiments (comparison, batting position) | Done: performance prediction works; position prediction tested and not feasible |
| 10 | FastAPI + React web app / PWA | Future |

## 9. Known limitations

- The Phase-1 inspector (`scripts/inspect_dataset.py`) targets Cricsheet **JSON**; use `scripts/load_raw.py` for the CSV datasets.
- Every player carries a Cricsheet person id, used for cross-competition identity. One SMAT player (`Lalchhuanliana`, 3 matches) appears in deliveries without an id or playing-XI entry and needs manual handling.
- **No Afghanistan matches:** the Cricsheet downloads contain no matches involving Afghanistan, so India v Afghanistan T20Is (e.g. Kohli's 122*, Rohit's 121*) are missing and career T20I totals are lower than official figures.
- SMAT coverage starts in 2015/16; T20I coverage of early years (2006-2015) is sparse.
- A few substitute fielders appear only as catchers without a Cricsheet id (`needs_review = 1`); this does not affect batting or bowling stats.
- ML feasibility is still to be validated.

Data © Cricsheet, used under its licence (see the `LICENSE.txt` shipped with each download).
