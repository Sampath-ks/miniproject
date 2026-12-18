# Production-readiness audit — Cricket Intelligence (11 pages)

Date: 2026-12-18. Branch `feature/cricket-intelligence-overhaul`, audited at 4ad5ebc plus the fixes below.
Nothing has been pushed, merged or deployed.

## Verdict: GO, conditional on the checks listed at the end

No Critical findings. Three High findings were confirmed, fixed and re-verified. The Medium and Low findings below are known and none of them blocks release.

## What was checked, and how

| Area | Method | Result |
|---|---|---|
| Tests and lint | `pytest` (171 tests), `ruff check .` | 171 passed, clean (after fixes) |
| Page rendering | Streamlit AppTest render of all 11 pages | No exceptions on any page |
| Statistical / ML accuracy | Independent review of every Phase 2 page against `git show 25882ce` and the analytics layer, with spot checks against the database | 1 High, 1 Low; everything else matches (list in the review notes below) |
| Security | CCG verify-security plus a manual review of HTML rendering, SQL construction, component actions and tracked secrets | No exploitable issue (9 scanner hits triaged as false positives) |
| Dependencies | `pip check`, pinned versions, CI matrix, bundles rebuilt from source | Consistent; committed bundles match a fresh build exactly |
| Memory | CDP: forced GC, then heap / DOM nodes / listeners / live WebGL canvases across repeated navigation | 2 leaks found and fixed (High) |
| Animation performance | rAF frame intervals, long tasks and CLS per page at 1×, 4× CPU and mobile (see `PHASE2_REVIEW.md`) | Within budget at normal speed; Medium on slow CPUs |
| Accessibility | axe-core 4.10 (WCAG 2.1 A/AA) on all 11 pages at 1440 and 390, including shadow DOM (checked by planting faults) | Desktop 0 violations; mobile: 1 ours (Medium), 1 Streamlit's (Low) |
| Navigation, filters, search, CSV | Top nav (desktop), sidebar nav (mobile), a filter rerun, every visible download button clicked | All 11 pages reachable on both; 15/15 CSV responses 200; same 13 export call sites as before the rebuild |
| Community Cloud | requirements, Python 3.14 note and CI, bootstrap from `deploy/`, file sizes, no build step needed | Compatible (see Medium M2) |
| CCG gates | verify-change, verify-quality, verify-security | Pass; warnings triaged below |

## High — fixed

**H1. Match Phases leaderboards ranked only the top 25** (`dashboard/phases.py`)
The leaderboard was cut to 25 rows by strike rate or economy, but the new sort tabs (Runs, Average, Boundaries, Wickets, Strike rate) only re-sorted those 25. Users saw the wrong leaders: in death overs, the Runs tab led with V Kohli (2,540) while MS Dhoni and HH Pandya were missing, and B Kumar and Arshdeep Singh were missing from Wickets.
Fix: the ranking now gets every qualifier. The table and its CSV keep the top 25, exactly as before.
Verified in the browser: Powerplay Runs shows RG Sharma 4,733, S Dhawan 4,560 and V Kohli 4,520 (the database's true top three) across all 131 qualifiers.

**H2. Overview leaked a WebGL scene on every visit** (`src/dashboard/web/src/overview.js`, `stadium.js`)
The Overview's scroll handler was attached to Streamlit's long-lived scroll container and never removed. It kept every previous hero, Three.js scene and WebGL context alive, and each stale handler kept running on every page. Chrome caps live WebGL contexts at about 16.
Fix: the component returns a cleanup function, and once the element has really left the page it removes the handler and destroys the stadium (`dispose` plus `forceContextLoss`).
Verified: live WebGL canvases after 8 visits went from 8 to 1. A filter rerun on the Overview still keeps the same scene (1 context created, not lost) and the scroll effect still works.

**H3. Analysis pages were kept in memory after navigation** (`src/dashboard/web/src/pages/kit.js`, `index.js`)
The shared heading-reveal observer kept watching headings the user had never scrolled to, which held each discarded page's whole DOM.
Fix: the cleanup unobserves a block's headings once it has left the page.
Verified: before the fix, each Overview ↔ Players round trip retained about 1,380 DOM nodes and 60 listeners. After it, nodes and listeners stay flat (1,270 / 1,453 nodes and 379 listeners from round 3 on). Across three full tours of all 11 pages, nodes stay at 1,545 → 1,550 and listeners at 396.

Raw data: `audit/leak-*.json`.

## Medium — reported, not fixed

| # | Finding | Where | Suggested action |
|---|---|---|---|
| M1 | The "How the game changed" facts list is a `<dl>` with a `<p>` as a direct child (axe: definition-list, serious). Screen readers may misread the list. | `src/dashboard/web/src/board.js:191-195` | Move the description outside the `<dl>` |
| M2 | CI never renders the pages: the smoke tests skip without the database, so UI code is untested on Python 3.14 (Cloud's runtime). Local runs use 3.10. | `.github/workflows/ci.yml`, `tests/test_pages.py` | Before go-live, run the app once on 3.14 or on a Cloud preview from this branch |
| M3 | On slow CPUs (4× throttling), fast sorting on the large rankings and on Profile causes 70–120 ms tasks and dropped frames. Within budget at normal speed. | rank / scatter blocks | Accept, or later virtualise the rank rows |
| M4 | On phones, the page list sits behind Streamlit's unlabelled "»" sidebar button, whose accessible name is the icon text "keyboard_double_arrow_right". It works but is hard to discover. | Streamlit chrome | Consider a visible menu label in `chrome.css` |

## Low — reported, not fixed

| # | Finding |
|---|---|
| L1 | The bowling ball-outcome band counts boundaries off no-balls against legal balls only, so "singles, twos, threes" is understated by about 0.5% of boundaries. |
| L2 | A transient "Download Button source error 404" appears in the console when leaving a page while it is still loading. Clicked downloads all return 200. |
| L3 | Streamlit's own mobile sidebar puts `aria-expanded` on a `<section>` (axe: aria-allowed-attr). This is framework markup. |
| L4 | A tampered websocket action with a non-numeric player id raises a page error. It can't happen through the UI. |
| L5 | Dead code: Plotly is no longer used by any page, only by old helpers in `theme.py` / `common.py` and their tests. Eight helpers are unused (`page_header`, `big_number`, `chart_note`, `html_block`, `metric_row`, `hchart`, `phase_axis`, `show_identity`). |
| L6 | The repository carries about 15 MB of review media (videos and screenshots in `docs/`) plus four root-level planning documents. Cloud clones all of it. |
| L7 | verify-quality: `charts.js` is 605 lines (over 500), two long functions in `matchups.py`, and 110 long-line notes. `ruff` is clean. |
| L8 | The heap grows slightly over repeated full tours (+1.1 MB, then +0.6 MB, shrinking). Worth watching; not a leak at this scale. |
| L9 | One AppTest run of Compare timed out at 240 s once. It didn't recur: 7.8 s alone, and passed in the rerun. |

## Security triage (CCG verify-security)

The scanner reported 4 "critical" and 5 "high" issues. All are false positives:

- **SQL "injection"** (`queries.py:506`, `build.py:283`, `scripts/refresh.py:172`, `scripts/compare_databases.py:70`): only constant SQL or hard-coded table names are interpolated. User input always goes through `?` placeholders.
- **innerHTML** (`overview.js`): a constant SVG string.
- **Path traversal** (`scripts/inspect_dataset.py`, `scripts/build_wordmark.py`): offline developer tools reading their own command-line arguments. The web app doesn't use them.

Also checked: every `unsafe_allow_html` call escapes its values or renders constants; client blocks set all text with `textContent`; component actions only open registered pages or a numeric player id; no secrets are tracked (`.env` is ignored).

## Statistical review: areas confirmed correct

Batting and bowling figures, run-source band, competition / dismissal / wicket-type shares, score distribution, best figures, phase economy, profile competition scope, form windows and reference lines, rank sort direction for lower-is-better metrics, versus bars and the 2% tie rule, matchup verdict thresholds, both heat maps, best batting position (the `best_position` rule), Models error duel and 80% coverage, Compare forecast ranges, Data page coverage, number rounding.

## Before deploying (the conditions)

1. Approve this report. Then push the branch and merge, both of which need your go-ahead.
2. Run the app once on Python 3.14 (M2), for example a Cloud preview deployed from this branch: open all 11 pages and one CSV download.
3. Optionally fix M1 (a one-line markup change).
