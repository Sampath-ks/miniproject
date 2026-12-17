# Regression results

Run on the final code, 17 December 2026.

| Check | Result |
|---|---|
| `pytest -q` (full suite) | **171 passed** in 106 s; no test removed or loosened |
| `ruff check .` | All checks passed |
| AppTest, every page in every mode | 0 exceptions |
| AppTest filter matrix: 4 filter combinations × 11 pages (IPL 2016–18; T20I, all players; SMAT one season; no competition selected) | 44 / 44 ok, 0 failures |
| Overflow at 1920 / 1440 / 1280 / 1024 / 768 / 390 / 360 px | no horizontal overflow |
| Keyboard focus walk | 0 focused elements without a visible ring |
| Reduced-motion chart tween (CDP emulation, 7 charts) | reduce: 0 ms on both visits; no-preference: 0 ms on the first visit, 280 ms after |

## Backend untouched

`git diff 4f6b62a --stat` on `src/analytics`, `src/machine_learning`, `src/database`,
`src/cricket_rules`, `src/ingestion`, `src/features`, `src/preprocessing`, `src/config.py`,
`requirements.txt`, `scripts`, `data` and `deploy` is empty. No statistical
calculation, model, evaluation method, schema or player classification changed. The new Bowling
phase section calls an existing query (`bowling_by_phase`), and every figure on screen still comes
from the database.

## Tests added

In `tests/test_theme.py`:

- `test_filter_chips_are_neutral_and_readable`: chips use raised surface and ink, at least 4.5:1.
- `test_primary_button_text_is_readable`: canvas-dark text on the accent, at least 4.5:1.
- `test_motion_is_gated`: press motion only under `prefers-reduced-motion: no-preference`; no
  `transition: all`, no `ease-in`.
- `test_streamlit_selectors_are_few_and_listed`: tightened to an exact allowed set of four test
  ids, and generated `[class*=` selectors are forbidden.
