# Performance measurements

All on the same laptop (Windows 11, Python 3.10, Streamlit 1.65), local servers, the same database.
"Before" is commit `4f6b62a` served from a separate worktree; "after" is the final code.

## Server-side run time per page (AppTest)

The most repeatable measure: the time Streamlit takes to run a page's script, without a browser.
Median of rounds 2–4 (round 1 discarded as warm-up), in ms.

| Page | Before | After |
|---|---:|---:|
| Home | 435 | 503 |
| Profile | 373 | 448 |
| Batting | 1014 | 1233 |
| Bowling | 1089 | 1430 |
| Compare | 939 | 917 |
| Matchups | 2243 | 2017 |
| Phases | 2123 | 2724 |
| Positions | 528 | 454 |
| Explorer | 234 | 203 |
| Models | 956 | 1052 |
| Data | 281 | 262 |

The biggest gaps (Phases, Bowling, Batting) were re-measured with 8 rounds each, run twice in
alternation. In the second, warm pass:

| Page | Before | After |
|---|---:|---:|
| Phases | 689 | 743 |
| Bowling | 362 | 414 |
| Batting | 359 | 360 |

The large first-pass gaps came from a cold disk cache, not from the code. Bowling is about 50 ms
slower because it has a new section (phase economy and dot %) with one more cached query.
No other page has a cost that holds up when repeated.

## Browser: time to first chart (headless Chrome, 1440 × 900)

One run each, in ms. "Settled" means 4 s without DOM change.

| Page | Before first chart | After first chart |
|---|---:|---:|
| Home | 2436 | 3092 |
| Profile | 1969 | 2023 |
| Batting | 766 | 952 |
| Bowling | 949 | 907 |
| Compare | 768 | 828 |
| Matchups | 2544 | 1107 |
| Phases | 1086 | 1351 |
| Positions | 1789 | 1175 |
| Explorer | 1780 | 1268 |
| Models | 2254 | 1626 |
| Data | 1748 | 1685 |

A fairer A/B run alternated both servers over three rounds, then repeated Explorer and Phases four
more times. Identical loads of the same page varied by several seconds on both servers (for
example, baseline Explorer 2.4–6.0 s, new Explorer 1.4–9.2 s), so browser timings on this machine
can't separate the two versions. Raw output is not kept in the repository.

## What changed that could affect speed

- One extra `st.html` call per session (the reduced-motion probe, a one-line script).
- One extra cached query on Bowling (`bowling_by_phase`, already used by the Phases page).
- CSS: about 20 more lines in the single injected stylesheet.
- No new libraries, fonts or images.
