# Phase 2 — Full application redesign review

Branch: `feature/cricket-intelligence-overhaul` (local commits only, nothing pushed or merged).
Recovery point before this phase: tag `checkpoint/pre-phase2-redesign` (25882ce).
Run locally: `.venv/Scripts/python.exe -m streamlit run app.py --server.port 8620` → http://localhost:8620

## What changed

The approved Overview language — near-black ground, one green accent, condensed display headlines,
numbers that roll rather than redraw — now runs through all eleven pages. Every page was recomposed
around the one thing it exists to answer, not re-skinned. All figures come from the same queries,
models and calculations as before; no player imagery is used anywhere.

The visuals are a client-side block library (`src/dashboard/web/src/pages/`, bundled to
`src/dashboard/web/pages.js` by `npm run build:web`) mounted from Python with `ui.block(kind, key, **data)`.
Blocks are Streamlit v2 components with stable keys, so the DOM persists across reruns and every
change of player, filter or measure animates from the value on screen instead of re-rendering.

| Page | Signature composition | Focal point |
|---|---|---|
| Overview | Stadium hero (approved in round 2) | Season headline |
| Player Profile | XL name masthead, competition switch, season timeline with whole-span reference line, form bars with Last 5/10/20 | Career lead figure (batting or bowling, whichever the player is) |
| Batting | Masthead + "where the runs came from" band (sixes / fours / running), dismissal and competition shares, score distribution; Leaderboard tab is a live ranking + strike-rate map | The run band |
| Bowling | Wickets lead, phase economy strip, ball-outcome band, best figures set as type | Phase economy strip |
| Player Comparison | Head-to-head tug bars on one scale, then by competition, by phase, season lines, next-innings forecast duel with ranges | The versus board |
| Batter vs Bowler | Name clash with a large VS, one-sentence verdict, outcome band; grid tab as a heat map | The verdict sentence |
| Match Phases | Over-by-over track with chapters (Powerplay / Middle / Death) that open on click; season × phase heat | The phase track |
| Batting Position | Batting-order sheet with ranked slots and the best slot set large; low-sample warnings | The best-position numeral |
| Player Explorer | Full-width scatter driven by the native axis pickers, marked players highlighted, ranking below | The scatter |
| Model Report | "Does the model beat recent form?" — model vs last-10 error duel, season lines, 80% coverage bars, feature importance ranking | The error duel |
| Data & Methodology | "From every ball to every figure." — five-step pipeline, coverage bars, gaps, glossary | The pipeline |

## Skills used

- **frontend-design** — primary authority: per-page composition, focal point, typography as structure, restraint.
- **taste-skill (design-taste-frontend)** — critic pass: one focal point a page, no card grids, no fade-on-scroll on every block, equal edges, real data only.
- **Emil Kowalski — animate, choreograph, animation-performance, apple-design** — motion system, choreography, profiling.

## Motion system

One shared runtime (`src/dashboard/web/motion.js`) prepended to every component:

- `Spring` — critically damped, retargets from the current value and velocity, so every motion is interruptible.
- `Counter` — numbers roll to a new value of the same measure, and swap (no roll) when the measure itself changes.
- `tabs()` — segmented controls with a sliding indicator.
- Transform and opacity only; no layout properties animated.
- `prefers-reduced-motion`: springs jump, masks and fades resolve instantly; checked in the browser with 0 elements left hidden.
- No scroll-linked motion and no scroll hijacking. Each page has one entrance; the rest of the motion answers the user's own actions (player change, sort, tab, click on a phase or a batting slot).

Not every effect is on every page: tug bars only on Compare/Matchups/Models, the phase track only on Phases, the order sheet only on Positions, scatter glides only on the leaderboards, Positions and Explorer.

Rankings keep only the rows on show in the DOM. A sort change moves existing rows to their new places in one batched write; rows entering fade in at their own place, and rows leaving fade where they stand.

## Performance (measured, headless Chrome via CDP)

Method: on each page, every in-block tab clicked twice at 140 ms intervals (interrupting transitions), batting-order slots and phase chapters clicked, then the page scrolled down and back up in 16 ms steps. Frame intervals are from rAF (the headless display runs at about 144 Hz, so p50 ≈ 7 ms). Long tasks are from PerformanceObserver; CLS from layout-shift entries. Raw results are in `phase2/perf/`.

**Desktop 1440×900, no throttling**

| Page | p50 ms | p95 ms | Long tasks | CLS |
|---|---|---|---|---|
| Profile | 7 | 8.1 | 0 | 0 |
| Batting leaderboard | 7 | 7.4 | 0 | 0.0004 |
| Bowling leaderboard | 7 | 13.8 | 0 | 0.0001 |
| Compare | 7 | 7.4 | 0 | 0 |
| Matchups | 7 | 7.1 | 0 | 0 |
| Phases | 7 | 7.4 | 0 | 0 |
| Positions | 7 | 7.8 | 0 | 0 |
| Explorer | 7 | 14.3 | 0 | 0 |
| Models | 7 | 7.6 | 0 | 0 |
| Data | 7 | 7.4 | 0 | 0 |

p95 is inside the 16.7 ms (60 FPS) budget on every page.

**Mobile 390 (DPR 2), no throttling:** p95 ≤ 14.1 ms on every page, no long tasks, CLS ≤ 0.0001.

**Desktop with 4× CPU throttling (a slow-laptop stand-in):**

| Page | p95 ms | Long tasks | Longest task ms |
|---|---|---|---|
| Matchups, Compare, Phases, Positions, Models | 7.6 – 16.4 | 0 – 1 | ≤ 93 |
| Data | 20.2 | 6 | 90 |
| Profile | 69.7 | 25 | 121 |
| Batting leaderboard (after fixes, 3 runs) | 35 – 56 | 7 – 14 | 79 – 93 |
| Explorer (after fixes, 4 runs) | 56 – 91 | 13 – 25 | 68 – 122 |

The Explorer ranking under 4× started at a 494 ms longest task. Rendering only the rows on show and batching their moves into one style flush brought it to 68–122 ms across runs. The headless measurements are noisy, so the range is reported rather than the best run.

## Verification

- `pytest`: **171 passed**. `ruff check .`: clean.
- An AppTest render of each of the ten page scripts raised no exceptions.
- Real browser, all 11 pages, desktop 1440 and mobile 390: no error alerts, no console errors. Screenshots are in `phase2/desktop/` and `phase2/mobile/`.
- Rapid interaction and interruption: covered by the perf runs above and by `phase2/interactions-demo.mp4` (69.9 s: Profile → Batting → leaderboard sorts → Compare → Matchups → Phases → Positions → Explorer → Data). Rank transitions were checked frame by frame.

## Preserved

All database queries, statistical calculations, ML models and forecasts, filters, player search, CSV downloads (every table keeps its download, under the same file names), accessibility labels, and the automated tests.

Changes in widgets, functionality kept:

- Profile `prof_window` segmented control → client-side Last 5 / 10 / 20 tabs on the form chart.
- Batting and Bowling leaderboard sort selectboxes → client-side sort tabs on the ranking (the table below each ranking is unchanged).

## Remaining limitations

- **Page navigation** still goes through Streamlit's page switch with the shell fade from round 1. A client-side router would mean moving off Streamlit's multipage model, which needs your approval, so it hasn't been attempted.
- **Slow CPUs:** with 4× throttling, the large rankings (Explorer, leaderboards) and the Profile page drop frames while sorting quickly: 70–120 ms tasks. At normal speed they are within budget.
- **Headless measurement:** the numbers come from headless Chrome with software compositing at about 144 Hz, not from a real mid-range phone. A device recording is still worth doing.
- **Demo video** is a screencast of the headless browser; it has no real pointer cursor.
