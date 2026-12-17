# Project Audit — Cricket Performance Analytics

Phase 0 audit, 2026-12-16. Read-only: no application code was changed for this audit.

Every finding is marked **Confirmed** (reproduced with a command, query or screenshot during this audit) or **Assumption** (plausible, not yet verified). Priorities: **P0** critical correctness/deployment, **P1** high priority, **P2** valuable, **P3** optional.

## 1. Baseline

| Item | Measured value |
|---|---|
| Git | `main` in sync with `origin/main` at `00ce986`; working tree clean |
| Tests | `pytest -q`: **52 passed** in 34 s (45 test functions, some parametrised) |
| Database | 2,224 matches, 520,625 deliveries, 2,447 players, 10 tables, 7 indexes |
| Latest match in data | 2026-10-24 |
| Load report | 0 read errors; 37 duplicate T20 World Cup matches skipped; 3 SMAT matches with one player lacking a Cricsheet id |
| Server-side page run (warm cache) | 0.14–0.42 s per page; Player comparison 2.5 s cold (model load) |
| Query timings (full default filter) | 10–100 ms; phase leaderboard 330 ms (full scan) |
| Cold-start database unpack | 0.4 s (19 MB gzip → 60 MB) |
| Saved model under numpy 2.3.4 / Python 3.13 / scikit-learn 1.7.2 | loads in 0.8 s, no warnings, predictions produced |
| Live site | https://cricket-performance.streamlit.app (Python 3.14 per build log) |

Screenshots of every page at 1440 px, plus Overview at 820 px and 390 px, were captured with headless Chrome over the DevTools protocol. They are in the session scratchpad, not the repository.

## 2. What works correctly (Confirmed)

- Ingestion reads both Cricsheet formats (modern two-file CSV and legacy single-file), deduplicates by match id, and validates every match.
- Scoring rules match standard conventions:
  - Balls faced exclude wides.
  - Legal balls exclude wides and no-balls.
  - Bowler runs = bat runs + wides + no-balls (byes and leg-byes excluded).
  - Bowler wickets = bowled, caught, caught and bowled, lbw, stumped, hit wicket.
  - Retired hurt / retired not out are not outs; super overs are excluded.
- Overs are never treated as decimals. Economy = runs × 6 / legal balls. Overs are displayed as `balls // 6 . balls % 6`.
- All rates are computed from summed totals, never by averaging averages. Every rate guards division by zero.
- The year filter uses the match date. The `season` column ("2007/08") is not used for filtering, which is correct.
- SQL values are parameterised; f-strings only interpolate code-controlled column names and constants.
- Earlier cross-checks against official figures matched (Kohli IPL 2016 = 973 runs; Chahal 221, Bhuvneshwar 198, Narine 192 IPL wickets to 2025).
- ML features use only prior innings (cumulative sums shifted by one; form window shifted). The scoring-environment feature uses only earlier matches. Priors in evaluation come from training years only.
- Deployment works: artifacts unpack, and the model loads under the cloud's newer numpy, so no retrain is needed.

## 3. Confirmed bugs

| ID | Pri | Finding | Evidence |
|---|---|---|---|
| B1 | **P0** | **Every India v Afghanistan T20I is missing**, so India T20I career totals are understated. | `grep -il afghanistan` over all 3,648 T20_MENS and 463 T20_MENS_WORLDCUP raw files finds **0** files. Kohli's T20I highest score shows as 113, but his widely reported career best, 122* v Afghanistan (Asia Cup 2022), is absent. The ingestion code does not filter Afghanistan: the matches are not in the raw files supplied. Whether Cricsheet itself has them is unverified. **Update (Phase 1, 2026-12-16):** a fresh download of Cricsheet's men's T20I archive (3,682 matches) contains 0 Afghanistan matches against any opponent. This is a source limitation; it is documented on the Data & methodology page and in `docs/data_refresh_2026-12-16.md`. |
| B2 | P1 | **Phase batting averages miss 1,040 dismissals (3.9%).** `batting_by_phase` and `phase_leaderboard` count an out only when `player_dismissed_id = striker_id`, so non-striker run-outs are dropped. | `batting_stats` has 26,407 outs; the phase logic counts 25,367. 1,049 primary dismissals are of the non-striker. Head-to-head is unaffected, because only bowler wickets count there. |
| B3 | P1 | **Year axes are unreadable:** tick labels are clipped to "202", "201". | Screenshots: Batting, Bowling, Player comparison. Years are plotted as rotated categories with an 8 px bottom margin. **Fixed (Phase 4):** numeric year axis, tick every 1/2/5 years. |
| B4 | P1 | **Category labels clipped** at the bottom of bar charts ("IPL", "T20I", "powerplay" cut off). | Screenshots: Batting, Player comparison. Same margin cause. **Fixed (Phase 4):** axis automargin in the shared helpers. |
| B5 | P1 | **Legend title "player" overlaps chart titles** on grouped and line charts. | Screenshot: Player comparison. **Fixed (Phase 4):** legend titles removed; legend has its own row. |
| B6 | P1 | **Donut legend labels truncated** ("caug", "bow", "run (…"). | Screenshot: Batting → "How the innings end". **Fixed (Phase 4):** donuts replaced by ranked share bars. |
| B7 | P1 | **On phones the sidebar opens over the content** (390 px), hiding the page until it is closed. | Screenshot `home_mobile`. Caused by `initial_sidebar_state="expanded"` in `app.py`. |
| B8 | P1 | **Small labels fail WCAG AA contrast**: tile and table labels in `INK_3 #6B7280` measure 3.78:1 on the surface (4.5:1 required). | Computed with the WCAG formula. |
| B9 | P1 | **The "running" indicator is hidden** (`stStatusWidget` set to `visibility:hidden` in the last lag fix), so users get no feedback during a slow rerun. | `src/dashboard/theme.py`. |
| B10 | P2 | **Versus card declares a winner on trivial differences**, e.g. strike rate 135.14 v 135.45. | Screenshot: Player comparison. |
| B11 | P2 | **Sidebar brand renders below the navigation** instead of above it. | Screenshot: every page. |

## 4. Potential bugs (Assumption — need investigation)

| ID | Pri | Finding | What to verify |
|---|---|---|---|
| A1 | P1 | Charts were not drawn about 9 s after the first navigation in headless Chrome. Later pages drew quickly, which suggests the Plotly bundle loads on first view. | Measure first-load chart time in a real browser (DevTools Performance). **Phase 4:** 2.8-3.2 s cold, 0.7-1.7 s warm (local, headless). |
| A2 | P2 | The Batter vs bowler page took about 15 s to finish rendering, although its queries take 10–20 ms. | Profile the browser side (scatter + two tables). **Phase 4:** 1.4-1.7 s (local, headless). |
| A3 | P2 | One cached SQLite connection is shared by all sessions. 8 threads × 30 queries gave **0 errors** but took 34.7 s, so concurrent users are serialised. | Load-test with concurrent sessions before changing it. **Phase 6:** per-cache-miss read-only connections; 8 sessions 3.7 s -> 1.1 s. |
| A4 | P2 | The model load was verified on Python 3.13, not 3.14 (the cloud version). | Check whether the live logs show "Loading prediction models" on every restart. **Phase 6:** `tests/test_deploy_model.py` loads the committed model; CI runs it on 3.14. |

## 5. Data coverage and statistical weaknesses

| ID | Pri | Finding (Confirmed) |
|---|---|---|
| D1 | P1 | **SMAT coverage is patchy.** Seasons present: 2015/16, 2017/18–2024/25. **2016/17 is missing**, 2024/25 has only 8 matches, and 2025/26 is absent. The UI does not show this. |
| D2 | P1 | **The "Indian player" definition is participation-based** (played SMAT or a T20I for India). 432 of 741 IPL batters are not classified Indian, and 196 of those finished their IPL careers before 2016, i.e. before the SMAT data begins. Some early-IPL Indian domestic players are therefore excluded from "Indian only" leaderboards. The share cannot be measured without nationality metadata; nationality must not be inferred from names. |
| D3 | P2 | **Shortened matches:** 32 D/L + 5 VJD matches, and 64 first innings ending under 120 balls with under 10 wickets. Phases use fixed over numbers, so the powerplay in reduced matches is mislabelled. Not documented in the UI. |
| D4 | P2 | **No data provenance on the site:** no "last updated" date, no per-year coverage, no methodology page. |
| D5 | P2 | **Sample-size safeguards are uneven.** Leaderboards use fixed minimums (100/120 balls); matchups default to 12 balls; best position needs ≥5 innings. Denominators are not always shown next to rates. |
| D6 | P2 | **"Best batting position" sounds prescriptive.** It is a historical impact ranking (average × SR / 100) and should be labelled as such. |

## 6. Machine learning weaknesses (Confirmed from `reports/ml_report.json` and code)

| ID | Pri | Finding |
|---|---|---|
| M1 | P1 | **At season level, last-10 form beats the ML blend on 3 of 4 targets.** Runs MAE 4.46 v 4.57 (ρ 0.855 v 0.841); SR 14.8 v 15.3 (ρ 0.719 v 0.696); wickets 0.238 v 0.248 (ρ 0.641 v 0.612). Only economy favours the model (0.805 v 0.855). **Correction (Phase 2):** this comparison used in-season season-level error, which is biased toward short form windows (late in a season they consist of that season's own innings). Scored on pre-season forecasts, the model beats raw last-10 form on all four targets in all seven test seasons 2020-2026. See PROJECT_PROGRESS.md. |
| M2 | P1 | **The per-innings gains are small.** Runs RMSE 21.67 v 21.89 for the career average (≈1%). Wickets MAE 0.805 equals the league-average baseline (0.804). |
| M3 | P1 | **The test period (2023+) was looked at during model development.** Model versions 1–5, including the environment-scaling design, were iterated after seeing test-period bias. The blend weight was chosen on 2022 validation, but the overall design was not chosen blind, so the reported test numbers are optimistic. All seasons up to 2026 have now been seen; there is no untouched holdout. **Phase 2:** stated on the Model report page; modelling choices locked on 2026-12-16; the first season after 2026-12-06 is the first true holdout (recorded in the bundle). |
| M4 | P1 | **Forecasts are single numbers with no uncertainty** (e.g. "40.65 runs"). Per-innings RMSE is about 22 runs, so the false precision is misleading. **Phase 2:** 80% ranges added for runs and economy (coverage 78.8% / 78.4% on later seasons); not for wickets (87%, too discrete) or strike rate. |
| M5 | P2 | The baselines are incomplete: no last-5 baseline and no unblended-model baseline. The "last-10" baseline is smoothed toward the league average, not raw. **Phase 2:** last-5, raw last-10 and unblended-model baselines added. |
| M6 | P2 | Minor evaluation leakage: `environment_by_match` fills the first 10 matches of each competition with an all-data average, and same-day IPL matches are ordered by match id. Negligible effect, but it should be fixed and documented. **Phase 2:** fixed (same-day matches excluded; first date uses a training-period prior), with unit tests. |
| M7 | P2 | No explainability: no feature importance is shown. The model version is shown, but the training date and dataset version are not stored in the bundle. **Phase 2:** permutation importance on held-out data, and training date, data version and library versions stored in the bundle. |
| M8 | P3 | The best-position ML experiment (30.1% v 41.5% for "most-used position" v 37% random) is correctly reported and not used. Keep it as is. |

## 7. Frontend design weaknesses

Judged against the brief's design principles and the Emil Kowalski animation standards (read from `github.com/emilkowalski/skills`).

| ID | Pri | Finding |
|---|---|---|
| F1 | P1 | **Generic template look:** centred gradient hero, gold-on-black, every block in a rounded card, uppercase eyebrow labels on every page. This is the "AI dashboard" pattern the brief rules out. |
| F2 | P1 | **Hierarchy comes from size, not structure:** a 5.4rem hero, 2.4rem page titles, and identical tile rows on every page. |
| F3 | P2 | **Section headers are near-invisible**: 0.84rem grey "Season by season" over a rule, so pages read as a flat stack of cards. |
| F4 | P2 | The donut is used for dismissal types; a ranked bar chart would be easier to read. **Done (Phase 4).** |
| F5 | P2 | **Brittle styling:** 10 `data-testid` selectors, 6 `data-baseweb` selectors, 1 `class*=` selector, and 12 `unsafe_allow_html` blocks. These can break on a Streamlit upgrade. |
| F6 | P2 | **Motion issues:** tile and card entrances use 0.5–0.9 s keyframes (the standard is under 300 ms for UI), `.tile:hover` lift is not gated behind `(hover:hover)`, and the versus bars restart on every rerun. Reduced motion is respected. |
| F7 | P3 | The "Deploy" button and menu appear in the local header (Streamlit default; not on Cloud). |

## 8. Deployment and maintainability

| ID | Pri | Finding (Confirmed unless noted) |
|---|---|---|
| R1 | P1 | **No CI.** Tests only run by hand (`.github/workflows` does not exist). **Fixed (Phase 6):** `.github/workflows/ci.yml`, ruff + pytest on 3.10 and 3.14. |
| R2 | P1 | **No data-refresh workflow.** Updating means downloading by hand, then running `load_raw` → `build_database` → `train_models` → `package_for_deploy`. **Fixed (Phase 6):** `scripts/refresh.py` with checks and atomic promotion. |
| R3 | P2 | **Environment drift:** local Python 3.10 / numpy 2.2.6, cloud Python 3.14 / numpy 2.3.4. Works today (A4). **Phase 6:** CI tests both versions; README states 3.14 for the hosted app. |
| R4 | P2 | `pytest` is installed in production via `requirements.txt`, and the file's header comment is stale. **Fixed (Phase 6):** `requirements-dev.txt`; header comment corrected. |
| R5 | P3 | A pandas FutureWarning appears during the database build (`src/database/build.py`). **Fixed (Phase 6):** `stats.concat_frames`; rebuild identical to the old build. |
| R6 | P3 | The model bundle stores no training date or data version (see M7). **Done (Phase 2):** bundle `info` has training date, data version, libraries. |

## 9. Tests

- Covered: reader (6), database build (9), analytics and page rendering (9), ML (8), bootstrap (1), config (4), dataset inspection (8).
- Gaps:
  - No test pins the phase-dismissal count (B2 would have been caught).
  - No regression tests against known scorecards.
  - No test for model-artifact compatibility across numpy versions.
  - No viewport or visual checks.
  - No export tests (no export exists).

## 10. Design skills required by the brief

| Skill | Status |
|---|---|
| `/taste-skill:design-taste-frontend` | **Not installed** and not found in the configured plugin marketplace. A source URL, or approval to search for and install it, is needed. Until then the design work proceeds without it. |
| Emil Kowalski skills (`github.com/emilkowalski/skills`, MIT, commit `8660ace`) | **Inspected: Markdown guidance only, no scripts.** Relevant skills: `review-animations`, `improve-animations`, `remove-animations`, `animation-performance`, `fix-layout-shift`, `emil-design-eng`. The repo is packaged as a Claude Code plugin marketplace; installing it needs your approval. Its rules were already applied in this audit (F6). |

## 11. Recommended improvements (summary)

See `IMPLEMENTATION_PLAN.md` for ordering, scope and verification.

1. Data: re-check Cricsheet for the Afghanistan matches (B1); fix phase dismissals (B2); show coverage and gaps (D1, D4); document the Indian-player definition (D2) and shortened-match handling (D3).
2. ML: rebuild the evaluation as rolling-origin with complete baselines (M1–M5); add validated prediction intervals (M4); state the M3 limitation openly; add permutation importance and a training-date stamp (M7).
3. Frontend: fix the confirmed chart and mobile defects first (B3–B9). Then build the new design system (broadcast + terminal direction from the brief), with motion cut to purposeful, sub-300 ms transitions.
4. Reliability: CI, a refresh script with atomic replacement, and split requirements.
