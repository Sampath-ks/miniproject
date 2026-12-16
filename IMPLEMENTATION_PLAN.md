# Implementation Plan — Cricket Performance Analytics overhaul

Based on `PROJECT_AUDIT.md` (finding ids such as B2 and M4 refer to it).

**Status: awaiting approval. No implementation has started.**

## Ground rules

- All work happens on a branch, `overhaul/phase-N-<topic>`, never on `main`. The owner reviews, merges and pushes; nothing is pushed without approval.
- One phase at a time. Each phase ends with: tests passing, every page rendered headlessly, screenshots compared, `PROJECT_PROGRESS.md` updated, and a results summary for approval before the next phase.
- No statistical definition changes silently. Every definition change is listed in the phase summary, with before/after numbers.
- The current database, model and `deploy/` artifacts stay untouched until a new build passes its checks (atomic replacement).
- Sizes are rough: S = under half a day, M = about 1 day, L = 2+ days of agent work.

## Decisions needed before starting

1. **Taste skill:** not installed and not in the configured marketplace. Provide its source, approve a search and install, or proceed without it.
2. **Emil Kowalski skills:** install the plugin from `github.com/emilkowalski/skills` (MIT, Markdown only), or keep using the guidance files read during the audit.
3. **Data re-download (B1, D1):** approve downloading fresh Cricsheet archives (free, public) to check whether the Afghanistan matches and the missing SMAT seasons exist upstream. The current raw data is kept until the new build passes.
4. **Accent colour:** the brief proposes lime `#C8F45A` (15.3:1 contrast, passes). Confirm it, or ask for a less saturated option; lime on near-black can drift toward the "crypto dashboard" look the brief rules out.
5. **Scope:** Phase 5 (new features) is large. Confirm it is wanted for this submission, or stop after Phase 4.

## Phase 1 — Correctness fixes and data transparency (P0/P1) · M

| Task | Finding | Verification |
|---|---|---|
| Fix phase dismissals: count an out when the dismissed player is the batter in question, striker or non-striker | B2 | New test: phase outs summed over phases equal `batting_stats` outs for sample players. Report before/after phase averages for 5 players. |
| Re-download Cricsheet T20I and SMAT data (if approved). Rebuild via a temp DB and swap only if the integrity checks pass. | B1, D1 | Afghanistan match count > 0 if upstream has them; Kohli T20I HS/runs re-checked against a public scorecard. Report what is still missing. |
| Add a **Data & methodology** page: source, last refresh date, per-competition/year match counts, known gaps (SMAT seasons, Afghanistan if still absent), statistical definitions, shortened-match handling, Indian-player definition and its limits | D1–D4, D2 | Page renders; figures come from live queries, not hard-coded text. |
| Store `built_at` and `data_version` in the DB (`meta` table) and show them in the sidebar | D4, R6 | Test the meta table exists after a build. |
| Show denominators beside rates (innings, balls, wickets). Make the minimum-sample sliders consistent across leaderboards, matchups and positions. | D5 | AppTest renders with min = 1 and with high minimums (empty state). |
| Rename "Best batting position" to **Best historical batting position**, explain the impact formula and its limits, and add a "low sample" flag | D6 | Copy reviewed; test for the low-sample flag. |
| Document shortened-match phase handling. Optionally scale phases by scheduled overs where the data provides them. | D3 | Count of affected matches shown on the methodology page. |

## Phase 2 — ML evaluation rebuild and uncertainty (P1) · L

| Task | Finding | Verification |
|---|---|---|
| Keep the current v5 model as the frozen baseline (`models_v5.joblib`) | — | Loads; predictions unchanged. |
| Rolling-origin evaluation (train ≤ Y, test Y+1, for Y = 2019…2025) with baselines: league average, career, last-5, last-10 (raw and smoothed), unblended model, blended model. MAE, RMSE, bias, season-level MAE and Spearman, all with n. | M1, M2, M5 | `reports/ml_report.json` regenerated; a table per target and season. |
| State the test-set-reuse limitation (M3) on the Model report. Lock the modelling choices now and treat the next season ingested as a true holdout. | M3 | Text present; holdout year recorded in the bundle metadata. |
| **Prediction intervals:** quantile gradient boosting (10th/90th percentiles) or chronological residual calibration, checked on held-out seasons for coverage (target ≈80%) and width | M4 | Coverage and width reported per target. Ship only if coverage is within ±5 points of target. |
| Fix the minor leakage in the environment fill and same-day match order | M6 | Unit tests on synthetic data. |
| Permutation importance on held-out data, shown as "what the model relies on" (not causal) | M7 | Values reproducible with a fixed seed. |
| **Decision rule:** if the model does not beat raw last-10 form on held-out seasons, the dashboard shows form with an interval and says so; the model stays in the report | M1 | Documented outcome either way. |
| Bundle metadata: training date, data version, library versions; an artifact-compatibility test | R6 | Test loads the artifact and checks its metadata. |

## Phase 3 — Design system (P1) · M

Direction from the brief: professional broadcast graphics combined with a quiet data terminal.

- **Tokens:** canvas `#0C1016`, surface `#151B24`, border `#29323E`, text `#E8EDF4`, accent subject to decision 4. Competition colours stay as they are (already validated for colour-blind readers).
- **Type:** Inter for the interface; a condensed face for headline statistics; Geist Mono (or JetBrains Mono) with tabular numerals for numbers. Self-hosted or Google Fonts, with no paid fonts.
- **Layout:**
  - Fewer cards: rules and spacing instead of boxes, one grid, a consistent 4/8 px spacing scale.
  - Section headers that actually structure the page.
  - Sidebar brand above the navigation (B11).
  - Sidebar collapsed on narrow screens (B7).
- **Components** (one module, no per-page CSS):
  - page header, stat strip with denominators, player identity block, comparison scorecard with a difference threshold (B10)
  - chart frame with title, unit, n and caveat
  - table, empty, loading, error and coverage-warning states, forecast-interval display
- **Selectors:** cut the brittle CSS (F5). Prefer theme config, `st.container(key=…)` classes and native components; keep the remaining selectors in one documented block.
- **Contrast:** every text token at least 4.5:1 (fixes B8). Keep the run-status indicator visible (fixes B9).

Verification: before/after screenshots at 1440, 820 and 390 px; WCAG contrast for every token; no horizontal overflow at 390 px.

## Phase 4 — Page-by-page redesign and chart audit (P1) · L

- Fix the confirmed chart defects first:
  - year axes as numbers, not rotated categories (B3)
  - margins large enough for category labels (B4)
  - legend titles removed (B5)
  - donut replaced by ranked bars for dismissal and wicket types, or labels fixed (B6, F4)
- Audit every chart against the brief's checklist: question answered, chart type, units, scale, n, colour, small screens.
- Then redesign each page in this order: Overview → Batting → Bowling → Player comparison → Batter vs bowler → Match phases → Batting position → Model report.
  - Overview: player search and coverage, no marketing hero.
  - Batter vs bowler: a matchup matrix only where samples allow.
  - Model report: the Phase 2 research report.
- Motion (Emil Kowalski standards):
  - Remove per-rerun entrances.
  - Keep one under-300 ms ease-out reveal on first mount.
  - Gate hover motion behind `(hover:hover) and (pointer:fine)`.
  - Use Plotly tweening only on filter changes.
  - Keep reduced-motion support.
- Verification: AppTest on every page and mode; screenshots at 3 widths; browser profiling for A1/A2, with before/after times.

## Phase 5 — New features (P2, optional per decision 5) · L

In this order, each one reusing the existing query functions:

1. CSV export on tables (Streamlit `download_button`).
2. Recent-form explorer: last 5/10/20 innings versus career.
3. Unified player profile.
4. Advanced player explorer: filters plus a scatter plot.

No PDF export unless it adds no deployment dependency. No spatial charts (no spatial data exists).

## Phase 6 — Performance, reliability, CI (P1/P2) · M

- Measure first; check every proposed index with `EXPLAIN QUERY PLAN`.
- Precompute phase aggregates if the phase leaderboard stays the slowest query.
- Re-test shared-connection concurrency (A3); switch to per-session connections only if measured contention justifies it.
- GitHub Actions: lint plus `pytest` on push and PR, using a small fixture database (the 60 MB database is not in git). Training and data refresh stay a separate manual workflow.
- `scripts/refresh.py`: download → validate → ingest → temp DB → integrity checks → train → evaluate → package. Atomic swap; working artifacts are never replaced by a failed build.
- Split `requirements.txt` and `requirements-dev.txt`; fix the stale comment; record the cloud Python version in the README (R3, R4).

## Phase 7 — Tests and documentation · M

- **New tests:**
  - phase-dismissal totals
  - known-scorecard regressions (values checked against public scorecards, cited)
  - zero-ball and zero-dismissal cases
  - empty filters
  - chronological-feature leakage on synthetic data
  - artifact compatibility
  - exports
  - page rendering for every mode
- **README:** problem, architecture diagram (from the actual code), data sources, statistical and ML methodology, results with the M3 caveat, limitations, and how to run, test and deploy.
- **Viva notes:** suitable for college evaluation.

## Tracking

`PROJECT_PROGRESS.md` is created when Phase 1 starts. It records the phase, completed and pending tasks, modified files, test results, measurements, decisions, blockers and risks, so work can resume from the last verified state.
