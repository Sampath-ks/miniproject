# Visual audit (before the overhaul)

Taken on 17 December 2026 from commit `4f6b62a`, at 1440, 768 and 390 px on all 11 pages
(screenshots in `screenshots/before/`). Each finding lists what was wrong and what changed.

| # | Finding | Where | Change |
|---|---|---|---|
| A1 | The accent was overused, and Streamlit drew white text on it (about 2:1, fails WCAG AA). Every filter chip in the sidebar was a filled green pill, so the accent stopped meaning "main action". | Sidebar chips, primary buttons | Chips are neutral (raised surface, ink text, 1 px border). The primary button keeps the accent with canvas-dark text (10:1). The accent is used only for the primary action, focus ring, active page and kicker dash. |
| A2 | Every page had the same skeleton (title, four figures, chart, chart), so nothing showed what each page was for. | All analysis pages | Each page now leads with its own subject: an identity line on Batting and Bowling, a phase view on Bowling, a window control on Profile, and a plain statement under the position figure. |
| A3 | The sidebar filters changed every number, but the page didn't say which filters were active. A screenshot of a page could not be read on its own. | All pages | A mono context line under every title: competitions / seasons / Indian or all players. |
| A4 | Batting and Bowling showed figures for a selected player but no identity (span, matches, team). | Batting, Bowling | `show_identity()`: name, first-to-last season, matches per competition, latest team. |
| A5 | Bar charts with one to three categories drew wide, blocky bars. | Competition splits | `bar()` uses a 0.55 bar gap when there are three or fewer categories. |
| A6 | The landing page read as an "Overview" of tiles rather than a front page. No headline, and search was below the fold. | Home | Masthead headline with the real match and delivery counts, player search directly under it, a stat strip, leaders, an index of analyses with one line each, and a coverage section linking to Data & methodology. |
| A7 | Phase labels said "Powerplay / Middle / Death" without the overs. | Phases, Compare, Bowling | `PHASE_LABELS`: "Powerplay 1–6", "Middle 7–15", "Death 16–20", in fixed order on every axis. |
| A8 | The active page in the sidebar was shown only by a grey pill, close to the hover state. | Sidebar | A 2 px accent rule on the left of the active link (`aria-current="page"`). |
| A9 | Bowling had no phase view, although the query (`bowling_by_phase`) already existed. | Bowling | "By phase" section: economy and dot-ball % by phase, with balls per phase in the note. |
| A10 | Profile always charted the last 20 innings; there was no way to look at recent form. | Profile | Segmented control: last 5, 10 or 20 innings, applied to both charts. |

Found during the redesign, also fixed:

- Date figures in the stat strip were clipped at 768–1280 px (home, models, data); the strip values
  now use `clamp()` sizes.
- A draft note said "of 2,705 who batted or bowled". 2,705 is the number of distinct players in
  `match_players`; only 2,672 batted or bowled. The note now says "of 2,705 who played".
- On a phone, the Analyses index read column-wise (all left-column items, then all right).
  It is now laid out row by row, with one gap size, so it reads in order when the columns stack.
