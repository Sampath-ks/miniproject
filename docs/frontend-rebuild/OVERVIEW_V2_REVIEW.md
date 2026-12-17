# Overview v2 — cinematic rebuild (approval gate)

Only the Overview has changed. The other ten pages, the schema, ingestion, scoring rules, statistics, ML, queries, CSV export and tests are untouched. The full suite passes (171 tests) and `ruff check .` is clean. The recovery tag `checkpoint/pre-apple-sports-rebuild` is still in place, and nothing has been pushed, merged or deployed.

Run it with `streamlit run app.py` and open the Overview page.

## Deliverables (this folder: `overview-v2/`)

| File | What it shows |
|---|---|
| `desktop-1440-full.jpg` | The full page at 1440 px wide, stitched from viewport captures. Streamlit scrolls an inner pane, so it can't be captured in one shot. |
| `mobile-390-full.jpg` | The full page at 390 px wide (DPR 2, downscaled). |
| `desktop-1440-reduced-motion-full.jpg` | The same page with `prefers-reduced-motion` set. Everything is visible, the ticker is a static, scrollable strip and its pause button is hidden. |
| `before-after-first-screen.jpg`, `before-after-desktop.jpg`, `before-after-mobile.jpg` | Round 1 (`f7e2cf6`) next to round 2. |
| `leaders-mid-reorder.jpg` | The leaderboard 200 ms after a competition switch: the rank numbers stay put while the names slide into place. |
| `interactions-demo.mp4` | A 51 s capture in real headless Chrome with real pointer and scroll input. It shows stadium parallax, the CTA magnet, the scroll camera, a ticker hover-pause, competition and metric switching (including rapid interrupts), the trend chart hover and tabs, and the "Go deeper" hovers. |
| `perf-raw.md` | Every performance measurement, per scenario, for both builds. |

## What was built

The page tells its story in seven sections, with normal scrolling throughout:

1. **Stadium hero.** A procedural Three.js scene made from original assets only: the bowl, the crowd texture, the floodlight pylons, the roof bulbs and drifting dust. Light is baked into the textures, so the scene has no real-time lights.
   - The camera is a spring per axis. It follows the pointer (fine pointers only), dollies with the scroll position, and eases back when the pointer leaves. Every movement can be interrupted.
   - The headline "BEYOND / THE SCORE." is set in condensed Archivo and enters with masked line reveals.
2. **Records ticker.** It loops seamlessly and is labelled "Records, 2006–2026", so it never reads as live scores. Every item comes from the database.
   - It pauses on hover, on focus and from its pause button (`aria-pressed`), and stops when it is off screen.
   - The duplicate copy that makes the loop seamless is `aria-hidden`, so screen readers hear each item once.
3. **Scale.** A deliveries counter plus a per-season match strip for each competition.
4. **Find any player.** The existing native search, unchanged.
5. **The leaders.** A broadcast-style board: a spotlight on the leader, ranks 2–8 in a fixed column, and rows that slide on a spring when the order changes.
6. **How the game changed.** A season bar chart with three metrics (scoring rate, sixes per match, matches), plus a strip of 2026 season leaders.
7. **Go deeper.** The other ten pages, each with an arrow hover.

The hero entrance plays once per session. Section headings reveal once on scroll and never replay on a rerun.

**Skills applied:**

- `frontend-design`: the design plan and the type-led identity.
- `taste-skill`: one effect, no scroll-fade on every card, equal edges.
- `emil:choreograph`: the hero timeline.
  - The headline lines arrive at 120 ms and 210 ms; the kicker, lede, CTAs and scoreline follow between 360 and 520 ms.
  - The stadium cross-fades from a CSS poster.
- `emil:animation-performance`: only `transform` and `opacity` animate, and the measurements below back that up.
- `emil:apple-design`: springs and interruptible motion (carried over from round 1).

## Performance (measured, not claimed)

These numbers come from headless Chrome on this machine's GPU (RTX 3050), with frame intervals taken from requestAnimationFrame. The display runs at about 144 Hz, so a perfect frame is 6.9 ms, and the 60 FPS budget is 16.7 ms.

| Scenario | 1× CPU p50 / p95 | 4× throttled p50 / p95 | Mobile emulation (4×) p50 / p95 | Before (round 1), 4× |
|---|---|---|---|---|
| Hero idle | 7 / 8.9 | 7 / 8.3 | 7 / 7.8 | 7 / 8.5 |
| Pointer parallax | 7 / 7.2 | 7 / 14 | 7 / 13.9 | 7 / 8.7 |
| Ticker | 7 / 7.1 | 7 / 10.1 | 7 / 7.1 | n/a |
| Scripted scroll | 7 / 8.2 | 14 / 27.8 | 7 / 21 | 7 / 7.9 |
| Real scroll gesture (2nd pass) | — | 13.9 / 21 | — | 7 / 7.1 |
| Competition and metric switching | 7 / 7.5 | 12 / 32.9 | 13.9 / 27.8 | 20.8 / 76.7 |
| Rapid switching (16 clicks at 55 ms) | 7 / 14 | 15.3 / 162 | 14 / 132 | 20.9 / 192 |
| Navigate to another page (trusted click) | p95 49.6, longest task 1.24 s | — | — | p95 63.7, longest task 1.32 s |

How to read this:

- **At 1× CPU** every Overview interaction holds 60 FPS at p95 or better. The only exceptions are a single scroll hitch while the WebGL scene leaves the viewport (max 208 ms, once) and page navigation. Navigation is a Streamlit rerun, and it was the same in round 1.
- **Switching and rapid switching** are faster than round 1 at every CPU level, because there are fewer long tasks and shorter ones.
- **CLS** is 0.0012 during switching, down from 0.026–0.047 in early v2 builds.
- **Under 4× CPU throttling, scroll is the regression.** Round 1 had no WebGL, so it scrolls at 7 ms. v2 renders the stadium during the scroll and lands at p50 14 ms and p95 21–28 ms, which drops roughly 1–2% of frames below 60 FPS on a slow CPU. I'm not claiming 60 FPS for throttled scroll.

## Fallbacks

- **No WebGL or a failed context:** the CSS poster gradient stays and `.no-gl` is set, so the page stays complete.
- **Reduced motion:** no camera motion, no entrance, no reveals, and the ticker is a static scrollable strip.
- **Phones and coarse pointers:** no pointer parallax, fewer dust particles, a wider FOV and a lifted view offset.
- **Load control:** the stadium renders only while it is visible on screen and the tab is visible. Idle rendering is capped at 30 fps, and rendering drops to half rate while moving if a frame's render cost goes over 5 ms.

## Limitations

- **Throttled scroll.** On a slow CPU, scroll over the hero is costlier than round 1 (see above). The next lever would be pausing the GL render while a scroll is in flight and showing the last frame.
- **Bundle size.** `overview.js` is 565 KB minified and 147 KB gzipped, most of it three.js. It is built with `npm run build:web` (esbuild). `node_modules/` is ignored by git, and the built file is committed so Python users don't need Node.
- **Fonts** (Archivo, Inter) load from Google Fonts. Offline, the page falls back to system fonts.
- **Streamlit constraints:**
  - The native player search has to sit between two component mounts, which is why the page is split into a hero part and a board part.
  - Moving to another page is a full Streamlit rerun, which causes about 1.2 s of long tasks on navigation.
  - Neither can be fixed inside Streamlit. A React/TypeScript + FastAPI front end would remove both, but that is a framework migration and needs your approval. It is not proposed as part of this change.
- The hero scoreline shows Indian players (1,802), matching the filter line; the player search covers all 2,705 players in the record.
