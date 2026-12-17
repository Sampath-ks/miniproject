# Project progress

Branch: `feature/cricket-intelligence-overhaul` (local commits only; nothing pushed or merged).
Plan: [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md). Audit: [PROJECT_AUDIT.md](PROJECT_AUDIT.md).

| Phase | Status |
|---|---|
| 0. Audit and plan | Done, approved |
| 1. Data correctness and provenance | Done, approved |
| 2. ML evaluation rebuild | Done, approved |
| 3. Design system | Done, approved |
| 4. Page redesign and chart fixes | Done, approved |
| 5. Features (profiles, explorer, form, heatmaps, CSV) | Done, approved |
| 6. Performance, CI, refresh script | Done, approved |
| 7. Tests and documentation | Done, awaiting review |

## Phase 7: tests and documentation (17 December 2026)

### Tests added (167 in total, all passing; ruff clean)

| Planned test | Where |
|---|---|
| Phase-dismissal totals | already present: `test_phase_outs_reconcile_with_career_outs`, non-striker run-out tests |
| Known-scorecard regressions, cited | `tests/test_known_scorecards.py`: Kohli IPL 2016 (16 inns, 973 runs, 640 balls, avg 81.08, SR 152.03, 4 x 100, 7 x 50), McCullum 158* (73 balls, 10 x 4, 13 x 6, 18 Apr 2008), Rohit 118 (43 balls, 12 x 4, 10 x 6, Indore 22 Dec 2017). Each matched the database exactly; sources (ESPNcricinfo scorecards) are cited in the test docstrings |
| Zero-ball and zero-dismissal cases | `tests/test_edge_cases.py`: out without facing a ball, never out, bowler with no credited wicket |
| Empty filters | `tests/test_edge_cases.py`: no competition selected = all; empty results keep their columns |
| Chronological-feature leakage | already present (`test_features_use_only_past_innings`, environment and same-day tests) |
| Artifact compatibility | already present, plus `tests/test_deploy_model.py` (Phase 6) |
| Exports | `tests/test_pages.py`: the table and its CSV hold exactly the columns shown |
| Page rendering for every mode | `tests/test_pages.py`: compare (bowlers), phases (bowling), explorer (bowlers), Overview -> profile and profile -> batting hand-offs; plus the existing every-page smoke test |

The scorecard and page tests need the real database and skip without it (as in CI).

### Documentation

- **README** rewritten from the current code and data: problem, pages, an architecture diagram that
  follows the actual modules, data coverage and source gaps, statistical definitions, ML method and
  results with the test-season caveat (M3), limitations, and how to run, refresh, test and deploy.
  The stale 2,224-match counts and the FastAPI/React roadmap are gone.
- **`docs/VIVA_NOTES.md`**: a two-minute summary, a demo route, numbers to remember, likely
  examiner questions with answers, and what to do if the demo misbehaves.

## Phase 6: performance, reliability and CI (17 December 2026)

### Measured first

Every page query, real database, default filters (median of 3; results are then cached
for all sessions, so only a first call pays this):

| Query | Time |
|---|---|
| Phase leaderboard, batting / bowling | 0.63 s / 0.31 s |
| One player's batting by phase | 0.24 s |
| Player list, leaderboards | 0.06-0.10 s |
| Everything else (20 queries) | under 0.05 s |

- **Indexes: not added.** Indexes on the dismissed-player columns and on phase (tested on a copy,
  with `EXPLAIN QUERY PLAN` and `ANALYZE`) cut batting-by-phase from about 0.46 s to 0.23 s and the
  phase leaderboards by about 20%, but grew the database from 64 MB to 83 MB (and the deploy
  archive with it). Moving the player filter inside the union gave no gain on its own. Not worth a
  schema change for cached queries under a second.
- **Concurrency (A3): changed.** 8 concurrent sessions x 18 queries: one shared connection 3.7 s,
  a connection per thread 2.0 s, a fresh read-only connection per cache miss 1.1 s (opening one
  costs about 0.06 ms). The dashboard now opens a connection per cache miss and closes it.

### Done

- **CI (R1)**: `.github/workflows/ci.yml` runs `ruff check` and `pytest` on every push and pull
  request, on Python 3.10 (local) and 3.14 (Streamlit Cloud). The real database is not in git;
  the page smoke tests skip without it. Nothing in CI downloads data or trains models.
- **Lint**: `ruff.toml` (pyflakes and pycodestyle errors); the four existing findings were fixed.
- **Refresh (R2)**: `scripts/refresh.py` runs download (with checksums) -> unpack (unsafe archive
  paths refused) -> candidate build -> integrity / foreign-key / non-empty checks -> comparison with
  the current database -> training and evaluation, in `data/refresh/<date>/`. `--promote` backs up
  the working database and model, then swaps each in with one atomic rename and archives the old
  raw folder; `--package` refreshes `deploy/`. A failure at any step leaves the working copy as it
  was. `train_models.train()` and `compare_databases.verdict()` are now reusable functions.
- **Requirements (R3, R4)**: `requirements.txt` has only what the app needs, with an accurate
  header; `requirements-dev.txt` adds pytest and ruff. The README now says the hosted app runs
  Python 3.14, and documents refresh, lint and CI.
- **R5**: the pandas all-NA concat FutureWarning is gone (`stats.concat_frames`). numpy's divide
  warning during training (rank correlation of a constant column) is gone too; the value is NaN
  as before.
- **A4**: `tests/test_deploy_model.py` loads the committed model and makes a forecast, so CI checks
  on Python 3.14 that the hosted app can use it without retraining.

### Verification

- **A real refresh run** (no `--promote`): downloaded today's Cricsheet archives (IPL 6.9 MB,
  SMAT 4.4 MB, T20I 12.4 MB), built and checked the candidate, compared it (0 matches added, removed
  or changed; 0 player totals changed: Cricsheet has nothing new since 16 December) and trained in
  117 s with exactly the Phase 2 results (runs pre-season error 6.346 v 7.686 for last-10). Nothing
  in use was changed.
- **R5 fix proven harmless**: the same raw files built with the old and the new code give identical
  databases: all 10 tables, about 680,000 rows, every value and its SQLite storage type
  (`EXCEPT` both ways); only `built_at` differs.
- **CI rehearsal**: a clean `git worktree` checkout (no data folder) with a fresh Python 3.13
  environment installed only from `requirements-dev.txt`: ruff clean. This caught a real bug:
  `--promote` failed on Windows (WinError 32) because `with sqlite3.connect()` does not close the
  connection, so the candidate file was still open when it was renamed. Fixed with `closing()` in
  refresh, compare, train and package (package now also refuses a database that fails its integrity
  check). After the fix: 140 passed, 11 skipped (page tests need the real database) on both 3.13 and
  3.10. Python 3.14 itself is not installed here; CI is the first run on it.
- Full suite in the working copy: 153 passed. AppTest: all pages, 0 failures.

### Left as is

- `data/refresh/2026-12-17/` (374 MB, ignored by git) holds today's candidate. It is identical to
  the working data, so it can be deleted; I have not deleted it.
- The phase queries stay the slowest (0.2-0.6 s on first call, cached after).

## Phase 5: new features (17 December 2026)

All features reuse the existing database and query layer; no new dependency, no new data.

### Done

- **CSV export**: `table(..., download=...)` adds a "Download CSV" button that exports exactly the
  columns shown (UTF-8 with BOM so Excel keeps accented names; no page rerun on click). Used on the
  leaderboards, every-innings tables (batting and, new, bowling), match-ups, phase tables, batting
  positions, recent form, the match-up grid and the explorer.
- **Player profile** (new page): who the player is over the whole database (matches per
  competition, span, latest team, whether they meet the Indian-player rule), batting and bowling
  headline figures, and **recent form**: the last 5 / 10 / 20 innings against the whole record,
  with a bar chart of the last 20 innings and the whole-record rate as a dashed line. A window is
  shown only when the player has that many innings. Overview's player search now opens it.
- **Player explorer** (new page): every player with a minimum number of balls, on any two
  measures, with median lines, up to 8 named players, and a sortable, downloadable table.
- **Heatmaps**:
  - Match phases: a season x phase grid (strike rate or economy). Seasons run down the side, so it
    also reads on a phone. Cells with fewer than 30 balls are left empty and say so on hover.
  - Batter vs bowler, new "Match-up grid" tab (moved here from Phase 4): chosen batters x chosen
    bowlers. Colour = strike rate against the pooled strike rate of the pairs shown (orange =
    batter faster, blue = slower); pairs under the minimum balls (default 18) stay empty.
  - Cell labels switch between ink and canvas colour so each meets 4.5:1 on its fill.
- New code: `src/analytics/form.py` (recent form), `src/analytics/grids.py` (grid cells and the
  sample-size rule), queries `bowling_innings`, `player_identity`, `phase_by_year`,
  `matchup_matrix`; helpers `heatmap`, `to_csv`, `file_slug` in `src/dashboard/common.py`.

### Verification

- New tests: `tests/test_form.py` (12: form windows, not-outs, empty input, bowling form, the four
  new queries on the synthetic database, both grid builders) and 3 more in `tests/test_charts.py`
  (heatmap labels on the right cells, label contrast, CSV helpers). Page smoke tests now include
  Data, Player profile and Player explorer. Full suite: 141 passed.
- AppTest: all 11 pages plus variants, 0 failures.
- A real CSV download from the explorer in headless Chrome produced
  `explorer_batters_min300.csv` with the table's headers and rows.
- Query times on the real database: match-up grid (10 x 10) 0.42 s, season x phase 17 ms,
  identity 2 ms.
- Screenshots at 1440 and 390 px; no horizontal overflow at 390 or 320 px on any of the 11 pages.
- Bug found and fixed while checking: heatmap labels were placed by name, and Plotly read a year
  label such as "2008" as position 2008, which squashed the grid. Labels are now placed by index
  (covered by a test).

### Limits

- The match-up grid uses players with 300+ balls under the filters; with "Indian players only"
  on, overseas bowlers are not offered. Turn it off to include them.
- Recent form follows the sidebar filters, so "last 10" means the last 10 innings in the chosen
  competitions and seasons.

## Phase 4: chart fixes and page pass (17 December 2026)

### Done

- **Shared chart helpers** (`src/dashboard/common.py`) fixed once, so every page gets the fix:
  - Years are a numeric axis with a tick every 1, 2 or 5 years, never rotated labels (B3).
  - Axes size their margins to their labels (B4).
  - Legends have no title and sit in their own row between the chart title and the plot; chart
    titles are pinned to the top-left of the figure (B5).
  - Value labels get 16% headroom above the longest bar, so "13,299" is no longer cut to "13,".
  - Lines are straight segments between seasons (a curve invented values between seasons).
  - Hover and label number formats are shared (`fmt_spec`), so counts no longer show as "1,243.00".
- **Donuts replaced** by `share_bars`: ranked horizontal bars of percentages with the count on
  hover; a long tail folds into "other"; match phases keep their fixed order and colours (B6, F4).
- **Pages moved onto the helpers**: Overview coverage chart and Player comparison grouped bars
  no longer build their own Plotly figures; Data and Model report page overrides were removed.
- **Overview**: new "Find a player" search with buttons that open the player's batting or
  bowling record (the target page's picker is set through `open_player`).
- **Chart notes** (`theme.chart_note`) give the sample size and unit under the competition,
  dismissal, wicket, score-distribution, phase-share and batting-position charts.
- **Player comparison**: the 80% ranges are now drawn as range bars (`theme.forecast`), one per
  player on a shared scale; the caption explains that differences under 2% are not lit.
- **States**: remaining `st.warning` / `st.info` boxes use `theme.state` (text tag + colour).
- **Tables**: missing values show "-" instead of "None" (`placeholder="-"`).
- Match phases: the numbers table is full width (it was cut off beside the chart).

### Verification

- `tests/test_charts.py` (12 tests) for B3-B6: numeric year axis and tick step, automargin,
  no legend title and a top margin that fits title + legend, label headroom, share bars (fold,
  order, colours, sum to 100%), straight lines, and no donut helper left.
- Full suite: 123 passed. AppTest: all 9 pages plus variants, 0 failures. The Overview to
  Batting hand-off was checked with AppTest (picked player arrives on the Batting page).
- Screenshots at 1440 (all pages), 820 (bowling) and 390 (home, compare, phases).
- No horizontal overflow at 390 or 320 px on any page. (The Phase 3 check used wrong URLs for
  Batter vs bowler and Batting position; both were re-checked with the right URLs and pass.)
- Load times, headless Chrome against the local server (not the audit's method, so only a rough
  comparison with its 9 s / 15 s): first chart on the first page 2.8-3.2 s cold, 0.7-1.7 s warm;
  Batter vs bowler fully drawn in 1.4-1.7 s (A1, A2). Not yet measured on Community Cloud.

### Not done in this phase (and why)

- **Batter vs bowler matchup matrix**: moved to Phase 5 with the other heatmaps, which need the
  same sample-size rules.
- **Entrance animation on first load**: not added. Phase 3 removed all entrances; the remaining
  motion is Plotly's 280 ms tween when data changes. Adding a reveal only because the plan listed
  it would go against the "no animation for its own sake" rule; it can be added if wanted.
- Reduced motion for Plotly's tween cannot be read server-side; the CSS has no motion left to gate.
- Quality gate: the chart helpers still take more than 5 parameters (they mirror Plotly's keyword
  style); optional arguments of the new helpers are keyword-only.

## Phase 3: design system (17 December 2026)

Direction: broadcast graphics combined with a quiet data terminal. Dark canvas, one muted sporting-green
accent, the IPL / SMAT / T20I colours unchanged. Taste Skill principles were applied (one system,
spacing scale, sentence-case labels, contrast floors, no scroll fades); its marketing-site gate
was not run, because its rules (photographs, hero entrance, dealt moments) conflict with the brief.

### Done

- Tokens in `src/dashboard/theme.py`: canvas `#0C1016`, surface `#151B24`, raised `#1C2430`,
  border `#29323E`, ink `#E8EDF4` / `#AEB8C5` / `#8B97A7`, accent `#A8C686`, status warning and
  error, spacing 4-64, radius 4/6/8.
- Type: Inter for UI and reading text, Barlow Condensed (OFL) for the hero and headline figures,
  JetBrains Mono for the scorecard values. Tabular numerals only inside stat components.
- `.streamlit/config.toml` rewritten to the same tokens (fonts, radius, dataframe colours, sidebar
  colours, minimal toolbar, so the Deploy button is hidden).
- Components: page header with kicker, left-aligned hero, ruled stat strip (replaces boxed tiles),
  section header with rule, callout, `state()` for empty / warning / error / coverage notes with a
  text tag (not colour alone), `identity()`, `chart_note()`, `forecast()` with range bar, and the
  scorecard (`versus`), which now declares no leader when two values are within 2% (audit B10).
- Brand: `assets/wordmark.svg` (stumps and bail mark plus the name as outlined paths), shown with
  `st.logo` above the page navigation (B11). Generator: `scripts/build_wordmark.py` (dev only).
- Motion: every entrance animation and keyframe removed. The only motion left is Plotly's 280 ms
  data transition and hover colour changes.
- The CSS now uses only two Streamlit selectors (was many). The rule that hid the "running"
  indicator is gone (B9), and pages no longer grey out during a rerun.
- `app.py`: `initial_sidebar_state="auto"`, so the sidebar collapses on phones (B7).
- `common.py`: empty and missing-model notes use `state()`; marker rings use the canvas colour.

### Verification

- `tests/test_theme.py` (41 tests): WCAG contrast for every text colour on every surface (worst case
  on raised: ink 13.3, ink-2 7.8, ink-3 5.3, accent 8.3), config.toml matches the tokens, no
  keyframes, no uppercase, at most 3 Streamlit selectors, scorecard leader threshold, forecast range
  shown only when calibrated, and the wordmark has no `<text>` element.
- Full suite: 111 passed. AppTest: all 9 pages plus the bowler and role variants run with 0 failures.
- Competition palette checked with the dataviz validator on the dark surface: passes.
- Screenshots before and after at 1440, 820 and 390 px (home, batting, compare, phases).
- No horizontal overflow at 390 or 320 px on any of the 9 pages.

### Left for Phase 4 (seen in the screenshots)

- Chart value labels clipped at the right end (e.g. the top bar in "Most runs").
- Legend titles ("player") overlapping chart titles; years rotated on the runs-per-year axis.
- Donut label placement; spline lines to become linear.
- Pages to adopt `forecast`, `identity`, `chart_note` and `state`; the compare caption says
  "brighter value leads", which is still correct but will be reworded alongside the new scorecard.

## Phase 2: ML evaluation rebuild (16 December 2026)

### Key finding: the season-level metric was biased

The audit (M1) concluded that last-10 form beats the model at season level. That comparison averaged every forecast made *during* a season against the season's actual average. Late in a season, a form window consists mostly of that season's own innings, so short windows look good. Raw last-5 form scored best on that metric, but worst per innings and worst pre-season.

The fix is to score the *pre-season* forecast: the one made before a player's first innings of the season, against that season's actual average. Measured this way, the ranking reverses.

The decision rule had been fixed in advance on the biased metric. It was switched to the pre-season metric **with your approval**, after the first run and before any result was used. The Model report page and `evaluation.py` record this history.

### Results (rolling origin, test seasons 2020-2026, pooled)

| Target | Pre-season error: model / raw last-10 / career | Model beats last-10 in | Dashboard shows | 80% range |
|---|---|---|---|---|
| Runs per innings | 6.35 / 7.69 / 6.60 | 7 of 7 seasons | model | shown, 78.8% coverage |
| Strike rate | 20.3 / 24.3 / 20.0 | 7 of 7 | model | not offered |
| Wickets per innings | 0.318 / 0.398 / 0.318 | 7 of 7 | model | not shown (87.3%, too discrete) |
| Economy | 1.05 / 1.25 / 1.19 | 7 of 7 | model | shown, 78.4% coverage |

Per innings, the model also has lower MAE and RMSE than raw last-10 form on every target.

Stated openly on the Model report page:
- The model is **not better than the career average** for strike rate or wickets.
- The **model alone** scored slightly better than the 50/50 blend on all four targets. The blend weight was not re-tuned on these seasons; it will be re-checked on the first new season.
- These seasons were seen during development. The design is locked as of 2026-12-16, and the first season after 2026-12-06 is the first true holdout.

### Done

- **Rolling-origin evaluation** (`src/machine_learning/evaluation.py`):
  - For each season Y, everything is fitted on seasons ≤ Y and scored on Y+1.
  - Seven methods per target: model (blended), model alone, league average, career average, raw last-5, raw last-10, smoothed last-10.
  - Metrics: MAE, RMSE, bias, pre-season and in-season season-level error and ranking, all with n. Per-season and pooled.
- **Prediction intervals** (`intervals.py`):
  - Chronological calibration: ranges are learned from the previous season's forecasts, binned by forecast size, and scored on the next season.
  - They handle tied counts (wickets).
  - A range is shipped only if its coverage is within ±5 points of 80%.
- **Decision rule in code:** the dashboard shows the model only for targets where it beat raw last-10 form; otherwise it shows form and says so. Today that means the model for all 4 targets.
- **Leakage fix (M6):** matches on the same day no longer inform each other's scoring level, and a competition's first date uses a training-period prior instead of an all-data average.
- **Permutation importance** on the most recent test season, with a fixed seed. Batting position dominates the runs model.
- **Bundle metadata:** training time, data build date and download date, last match, the date choices were locked, and Python/scikit-learn/numpy/pandas versions. Model version is now 6.
- **Model report page rebuilt:**
  - The decision table.
  - Per-target error by season and pooled tables.
  - Range reliability.
  - Importance.
  - Generated notes on the career-average and blend findings.
  - The limits callout.
  - Fixed the clipped-chart bugs on this page.
- **Player comparison:** forecasts name their method and show 80% ranges for runs (batting) and economy (bowling).
- **README ML section** corrected. It wrongly said "tested on 2023+" and "beats the career average on every target".
- **Frozen v5 baseline** at `data/processed/models/models_v5.joblib`. It loads, and its predictions under the new code are identical to the old code's for 50 sample players.
- **`deploy/` repackaged** with the v6 model.

### Verification

| Check | Result |
|---|---|
| pytest | 70 passed (59 before; new tests for folds, raw windows, the pre-season metric, environment leakage, intervals, forecast selection, metadata and the deployed artifact) |
| AppTest, all 9 pages plus control interactions | 0 exceptions |
| Model report and comparison pages | screenshots reviewed at 1440 px |
| Frozen v5 predictions under the new code | identical for 50 players |
| Quality gates (verify-quality, verify-change) | pass; the long-function and naming warnings in new code were fixed |

### Notes for later phases

- Retraining now takes about 3 minutes, because the rolling evaluation runs 8 folds. The cloud only retrains if the deployed model can't be loaded.
- The chart-helper bugs on the other pages (legend titles overlapping chart titles, clipped axes) remain for Phase 4. This page has local fixes that Phase 4 should fold into the shared helpers.
- `reports/ml_report.json` is gitignored; the same report is stored inside the model bundle.

## Phase 1: data correctness and provenance (16 December 2026)

### Done

- **Phase dismissals fixed (B2).**
  - A batter run out at the non-striker's end is now counted in that phase. Before, 1,040 such dismissals (3.9%) were missed.
  - This applies to both `batting_by_phase` and the phase leaderboard.
  - For Kohli, Rohit, Dhoni, Samson, Pandya, Jadeja, Suryakumar and Gill, the sum of phase outs now equals career outs exactly.
- **Fresh Cricsheet data.**
  - Downloaded, built into a separate database and compared with the old one: 0 regressions, 0 duplicates, integrity ok.
  - Only then installed. Adds SMAT 2026/27 (133 matches) and 3 India T20Is.
  - Report: [docs/data_refresh_2026-12-16.md](docs/data_refresh_2026-12-16.md).
- **Afghanistan (B1) explained.** Cricsheet's T20I archive has no Afghanistan matches at all. This is documented as a source gap, not patched.
- **Provenance.**
  - A new `meta` table records the schema version, build time, source, download date, URLs, and the first and last match.
  - The sidebar shows the data date.
- **New "Data & methodology" page.**
  - Sources and licence.
  - Matches per year.
  - A seasons table with partial seasons flagged.
  - Known gaps.
  - Every statistical definition.
  - Phase limits in rain-shortened matches, with counts.
  - The Indian-player definition and its limitation.
- **Batting position page.**
  - Relabelled "Best historical batting position".
  - Warns when the best position has fewer than 15 innings.
  - Explains its method and limits.
- **Match phases page.** Notes that phases are approximate in rain-shortened matches.
- **`scripts/compare_databases.py`.** A reusable before/after check for future data refreshes.
- **Models retrained** on the new data and `deploy/` repackaged (20.2 MB database, 1.2 MB model).

### Verification

| Check | Result |
|---|---|
| pytest | 59 passed (was 52; 7 new tests for phase dismissals, provenance and coverage) |
| AppTest, all 9 pages plus control interactions | 0 exceptions |
| Data comparison | 0 removed, 0 changed matches, 0 player regressions |
| Database integrity / foreign keys | ok / 0 violations |
| Model loads (model version 5) | yes |
| Deploy copy | decompresses, integrity ok, 2,360 matches, meta present |
| Data & methodology page | desktop (1440 px) screenshot reviewed, chart clipping fixed. On mobile (390 px) the sidebar opens over the content; this affects every page and is scheduled for Phase 4 |

### Rollback

- `data/processed/cricket_2026-12-10.db.bak`
- `data/raw_archive_2026-12-10/`
- `data/processed/models/performance_2026-12-10.joblib.bak`
- Each change is a separate local commit, so it can be reverted on its own.

### Known open items (planned for later phases)

- 20 players without a Cricsheet id: 19 are fielder-only; 1 has 37 balls batted. They are flagged, not merged.
- Model scores are not comparable with the previous run because the test set grew. Phase 2 rebuilds the evaluation.
- The chart-helper bugs on the other pages are not fixed yet (B3–B9: clipped axes, overlapping legend titles). Phase 4 fixes them.
