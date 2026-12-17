# Frontend rebuild: Overview page (approval gate)

Apple Sports-inspired direction, first page only. The other ten pages inherit the
new shell (top navigation, filter popover, palette, type) but are not yet redesigned.
Recovery point before any change: tag `checkpoint/pre-apple-sports-rebuild`.

## What was built

| Part | How |
|---|---|
| Shell | `st.navigation(position="top")`, 11 short page names in one row; translucent top bar; a selection pill that slides between links (CSS transition on a sampled spring curve); 240 ms cross-fade of the content when the page changes (not on reruns). |
| Filters | The sidebar is gone. Filters in force are one line at the top of every page; a **Filters** popover holds competitions (pills), seasons and the Indian-players toggle. Same widget keys as before. |
| Masthead | Headline, one sentence on what the data is, a four-figure scoreboard that counts up once per session. |
| Player search | Native searchable select (styled), **Open profile** and **Compare**. Kept native so `test_overview_search_opens_the_profile` still holds. |
| Leaders | Competition segmented control (All, IPL, SMAT, India T20I) and measure tabs (Runs, Wickets, Strike rate, Economy). The No. 1 player is set large in the accent; places 2-8 reorder by gliding to their new rank. Every name opens the player profile. Switching happens in the browser: the data for every scope is sent once, so there is no rerun. |
| Matches by season | Custom bar chart per scope, latest season in the accent, hover readout. |
| Latest season | Most runs, most wickets, fastest scorer, best economy for the latest season under the filters, each linking to the player. |
| Go deeper | All ten analyses as a two-column index. |

All figures come from the existing queries (`batting_leaderboard`, `bowling_leaderboard`,
`coverage_by_year`, `overview`, `meta`, `competitions`). Qualifiers are printed on the page
(strike rate 500+ balls, economy 600+ balls; season: 150+ / 180+). No figure is invented;
no player photographs are used because none are licensed in the project.

## Design tokens

Canvas `#08090B`, surface `#18191D`, raised `#232428`, ink `#F5F5F7`, secondary `#B4B4BA`,
labels `#8E8E95`, accent `#30D158`. Every text colour passes the existing WCAG tests
(`tests/test_theme.py`; worst case labels 4.8:1 on raised). Type: Inter (SIL OFL) with optical
sizing, tabular numerals, tight tracking on display sizes. The wordmark was rebuilt with
Inter Bold (`scripts/build_wordmark.py`).

## Motion and how it was measured

Rows, bar fills, season bars, the segmented pill, the tab underline and the nav pill move
with **CSS transitions on `transform`/`opacity`** timed by a critically damped spring
sampled into `linear()`. They run on the compositor, and a new target set mid-flight starts
from the element's current on-screen position. Only the two headline figures count with a
JavaScript spring (text cannot be composited); supporting figures change instantly.
Reduced motion: all transitions 0 s, values land at once (verified with emulated
`prefers-reduced-motion`).

Measured in headless Chrome over the DevTools protocol, 1440x900, scripted sequence of
9 scope/measure switches including two deliberate mid-flight interruptions:

| Measure | Native CPU | CPU throttled 4x (mid-range phone proxy) |
|---|---|---|
| Main-thread frames (rAF) | 60.0 fps, p95 17.0 ms, p99 17.1 ms, 0 over 25 ms | 35 fps, p95 50 ms |
| Compositor draws | p50 16.67 ms, p95 18.7 ms, 0 dropped BeginFrames | p50 16.6 ms, p95 30.5 ms, 1 dropped BeginFrame |
| Long tasks (>50 ms) | 0 | yes, at each switch |
| Layout shift (CLS) | 0 | 0 |

Interruption check: the scope pill heading to SMAT was redirected to All mid-flight;
sampled every frame it went 0 -> 158 px -> 0 with a largest single-frame step of 33.5 px
(segment width 96 px): continuous, no jump.

What the numbers say: on a capable machine the page holds 60 fps through every
interaction. At 4x throttling about one frame in eight is late at the moment of a switch
(the DOM update of names and values), not during the glide itself. The trace before the
move to compositor transitions showed the cost was style/paint/layerize of ~35 inline
transforms per frame, not JavaScript; that is what was changed.

## Streamlit: what works and what limits it

Works: a components-v2 element is **kept across reruns** and receives new data in place
(probed: same element, re-invoked, no cleanup), so a filter change in Python animates
from what is on screen. Client-side controls need no rerun at all.

Limits found while building:

1. Native widgets (select, popover, buttons, slider) are Streamlit's own React components:
   they can be restyled with CSS, not given custom motion (the popover opens with
   Streamlit's own animation).
2. Changing page is a server round-trip; the new page appears when its script has run.
   A cross-fade after load is possible, shared-element transitions between pages are not.
3. On phones the top navigation collapses into Streamlit's drawer, which can only be
   restyled.
4. Chrome styling relies on `data-testid` hooks that may change between Streamlit releases
   (kept in one file, `src/dashboard/web/chrome.css`).
5. Plotly charts on the other pages can only tween with Plotly's own transition.

Recommendation: stay on Streamlit for the rebuild of the remaining pages, using the same
component approach for headline figures, scorecards and comparisons. A React + TypeScript +
Motion front end over FastAPI (keeping `src/` unchanged) is only needed for shared-element
page transitions, a custom mobile navigation and motion inside form controls. Not started
without approval.

## Files

- `src/dashboard/ui.py`: registers the components; `src/dashboard/web/`: `motion.js`
  (shared), `overview.js/.css`, `shell.js`, `chrome.css`.
- `dashboard/home.py`: the Overview, rewritten. `app.py`: top navigation, filter bar.
- `src/dashboard/common.py`: `filter_bar()` replaces `sidebar_filters()`.
- `src/dashboard/theme.py`, `.streamlit/config.toml`: token values only.
- Screenshots and `interactions.mp4` (14.7 s, 60 fps) in `overview/`.

Tests: all 171 existing tests pass, none modified. Ruff: clean.
