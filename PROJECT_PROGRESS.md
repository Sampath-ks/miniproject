# Project progress

Branch: `feature/cricket-intelligence-overhaul` (local commits only; nothing pushed or merged).
Plan: [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md). Audit: [PROJECT_AUDIT.md](PROJECT_AUDIT.md).

| Phase | Status |
|---|---|
| 0. Audit and plan | Done, approved |
| 1. Data correctness and provenance | Done, approved |
| 2. ML evaluation rebuild | Done, awaiting review |
| 3. Design system | Not started |
| 4. Page redesign and chart fixes | Not started |
| 5. Features (profiles, explorer, form, heatmaps, CSV) | Not started |
| 6. Performance, CI, refresh script | Not started |
| 7. Tests and documentation | Not started |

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
