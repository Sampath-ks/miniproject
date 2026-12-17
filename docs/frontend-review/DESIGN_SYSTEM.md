# Design system: Cricket Performance Analytics

Direction: **broadcast graphics, editorial sports pages and a quiet data terminal.** Precision,
credibility and restraint: the data is the visual, and colour is spent only where it carries
meaning. Everything below lives in `src/dashboard/theme.py` (tokens, CSS, components) and
`.streamlit/config.toml` (Streamlit's own theme); `tests/test_theme.py` checks the rules.

## Colour

The interface stays neutral; one accent marks the main action, the focus ring and position.

| Token | Value | Use | Contrast |
|---|---|---|---|
| `CANVAS` | `#0C1016` | page ground (not pure black) | |
| `SURFACE` | `#151B24` | callouts, inputs, table headers | |
| `RAISED` | `#1C2430` | chips, tooltips | |
| `SIDEBAR` | `#10151D` | sidebar ground | |
| `BORDER` / `HAIRLINE` | `#29323E` / `#1F2731` | section rules / cell dividers | |
| `INK` | `#E8EDF4` | headings, figures, reading text | 13.3:1 worst case |
| `INK_2` | `#AEB8C5` | sub-lines, table text | 7.8:1 |
| `INK_3` | `#8B97A7` | labels and notes only | 5.3:1 |
| `ACCENT` | `#A8C686` | primary button, focus ring, active page, kicker dash | 8.3:1 |

- **Accent budget.** Filled only on the one primary button per view (with canvas-dark text,
  10:1). Elsewhere it is a 2 px line: the focus ring, the active page's left rule, the kicker dash.
  Filter chips are neutral (raised + ink); Streamlit's default was white on the accent (about 2:1).
- **Data colours are separate from the interface.** Competitions IPL `#338CED`, SMAT `#E76624`,
  T20I `#00A888` (validated for colour-vision deficiency on the surface); players A / B use the same
  blue / orange; phases are one blue ramp, light (powerplay) to dark (death); heatmaps use one
  sequential blue ramp or a blue / neutral / orange diverging ramp around a meaningful centre.
- Status colours (warning `#D9A441`, error `#E5675A`) always come with a written tag ("Note",
  "Coverage", "Error"), never colour alone.

## Type

| Role | Face | Size / weight |
|---|---|---|
| Overview masthead | Barlow Condensed | clamp(40, 4.4vw, 60) / 600, balanced wrap |
| Page title | Inter | 40 (30 on phones) / 650 |
| Section title | Inter | 20 / 600, on a 1 px rule |
| Reading text | Inter | 16 / 1.6, `INK_2` |
| Labels, notes, kicker | Inter | 13 / 500, `INK_3`, sentence case, never tracked capitals |
| Stat figures | Barlow Condensed | clamp(24, 2.5vw, 36); Overview clamp(26, 2.9vw, 44); never wrap |
| Player name | Barlow Condensed | 34 (28 on phones) |
| Scorecard and forecast values | JetBrains Mono | 15 / 20 |
| Filter readout | JetBrains Mono | 13 |

- Tabular numerals inside stat components; figures shrink with the viewport instead of wrapping
  or clipping (checked at 1920, 1440, 1280, 1024, 768, 390 and 360 px).
- A figure never outgrows the page title.
- Fonts: Inter from Streamlit's config; Barlow Condensed and JetBrains Mono from Google Fonts with
  `display=swap` (text shows at once in a fallback face).

## Space and shape

- Spacing scale 4, 8, 12, 16, 24, 32, 48, 64 (`SPACE[1..8]`); content max width 1280.
- Radius "sharp" family 4 / 6 / 8 (`RADIUS`), the data-tool setting; no pills, no shadows, no
  gradients, no glass.
- Structure comes from rules, not boxes: the stat strip is one ruled row; sections open on a 1 px
  rule; there is never a box inside a box.

## Shell

- Sidebar: wordmark (stumps and bail) above the navigation; the active page carries a 2 px accent
  rule on its left edge (`aria-current="page"`); filters below a "Filters" kicker; neutral chips.
- **Filter readout under every page title** (monospace): competitions / seasons / Indian or all
  players, so the context is visible without opening the sidebar (which is collapsed on phones).
- The page greying Streamlit applies during a rerun is turned off; the running indicator stays.

## Components (`theme.py`)

`page_header` (kicker, title, purpose, filter readout) · `hero` (Overview masthead) · `tiles`
(stat strip) · `section` · `identity` (player name, span, matches, latest team) · `big_number` ·
`callout` · `state` (empty / warning / coverage / error, with a written tag) · `versus` (two-player
scorecard; differences under 2% are not lit) · `forecast` (value with 80% range bar) ·
`chart_note` (sample size, unit, caveat under a chart).

## Charts (`common.py`)

- One template (`cricket`): transparent ground, recessive hairline grid, untitled legends in their
  own row under the title, titles pinned top-left, hover labels on the raised surface.
- Helpers: `bar`, `hbar`, `share_bars` (ranked percentages, replaces donuts), `line` (straight
  segments), `scatter`, `heatmap` (labels pick ink or canvas colour per cell for 4.5:1).
- Years are numeric axes with at most about six ticks (never rotated); value labels have headroom
  (16% vertical, 30% horizontal); two or three bars are drawn slim, not as half-page blocks.
- Phases are always labelled with their overs: "Powerplay 1-6", "Middle 7-15", "Death 16-20".
- Every analytical chart carries its sample size in a `chart_note`.

## Motion

| What | Value | Gate |
|---|---|---|
| Chart data change | 280 ms, cubic-out | off (0 ms) unless the browser has reported no reduced-motion preference |
| Button press | scale(0.97), 100 ms, cubic-bezier(.23, 1, .32, 1) | `prefers-reduced-motion: no-preference` |
| Link hover colour | 150 ms, ease | real pointer only, and no reduced-motion preference |
| Entrances, staggers, hover lifts, loops | none | |

The reduced-motion setting reaches Python through a cookie (`rm`) written by a one-line script
(`st.html(..., unsafe_allow_javascript=True)`) and read with `st.context.cookies`; unknown counts
as "reduce", so nobody who asked for less motion is animated by mistake.

## Focus and keyboard

A 2 px accent ring with a 2 px offset on `:focus-visible` for links, buttons, tabs and focusable
regions (doubled pseudo-class to outrank Streamlit's `outline: none` without `!important`). Mouse
clicks show no ring.

## Streamlit hooks

Only these Streamlit selectors are styled (listed in `theme.py`, enforced by a test):
`stMainBlockContainer` (width, top padding), `stMultiSelectTagsContainer` (neutral chips),
`stSidebarNavLink[aria-current]` (active page), `stBaseButton-primary` (readable text on the
accent), plus `[data-stale]` (no greying during reruns). No generated class names are used.
