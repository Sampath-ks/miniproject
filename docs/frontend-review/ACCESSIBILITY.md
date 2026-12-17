# Accessibility findings

Checked against WCAG 2.1 AA in headless Chrome on the final code (17 December 2026).

## Fixed in this overhaul

| Issue | Before | After |
|---|---|---|
| Filter chips: white text on the accent | about 2:1 (fails 1.4.3) | ink on raised surface, about 13:1 |
| Primary button: white text on the accent | about 2:1 (fails 1.4.3) | canvas-dark text on the accent, about 10:1 |
| Active page shown only by a grey fill close to the hover state | weak (1.4.11) | 2 px accent rule plus `aria-current="page"` |
| Chart tween ignored reduced motion | animated for everyone (2.3.3) | 0 ms unless no-preference is reported |
| Press and hover transitions | n/a | only under `prefers-reduced-motion: no-preference` |
| Mobile reading order of the analyses index | column-wise | row by row, matches the visual order (1.3.2) |

## Kept from the release review (commit `4f6b62a`)

- A visible 2 px accent focus ring with 2 px offset on `:focus-visible` for links, buttons, tabs
  and focusable regions. Mouse clicks show no ring.
- Text contrast on the canvas: ink 13.3:1, secondary 7.8:1, labels 5.3:1, accent 8.3:1.
- Status colours always come with a written tag, never colour alone.

## Checks run

| Check | Result |
|---|---|
| Keyboard walk, 60 Tab presses, on Home, Bowling and Profile | 0 focused elements without a visible ring (Home run three times; an earlier run during a rerun counted 5, which did not reproduce) |
| Horizontal overflow at 1920, 1440, 1280, 1024, 768, 390, 360 px, all 11 pages during the redesign and Home, Bowling, Profile on the final code | no page wider than the viewport |
| Running CSS animations with reduced motion emulated | none |
| `tests/test_theme.py` | focus ring, chip contrast, primary-button contrast and motion gating are tested |

## Not fixed (Streamlit limits)

- The data grid (`st.dataframe`) draws on a canvas. Its font, tabular numerals and some focus
  behaviour cannot be styled from the app.
- Plotly's hover tooltips are mouse-only. Most charts label their values directly or sit beside
  a table, but not every chart has a keyboard-reachable equivalent.
