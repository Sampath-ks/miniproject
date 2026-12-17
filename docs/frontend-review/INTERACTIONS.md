# Interaction changes

Decided with `emil:animate` (see `SKILLS.md`). The dashboard reruns on every widget change, so
anything that animates on mount would replay on every click. Nothing enters, staggers or loops.

| Interaction | Before | After | Purpose |
|---|---|---|---|
| Button press | none | `scale(0.97)`, 100 ms, `cubic-bezier(.23, 1, .32, 1)`, on `:active` (not disabled) | Feedback: confirms the press before the rerun result arrives |
| Link hover (sidebar, index, page links) | instant colour change | background and colour, 150 ms `ease` | State: softens a change that happens dozens of times a session |
| Chart data change (filter, player, window) | 280 ms cubic-out for everyone | 280 ms only when the browser has reported no reduced-motion preference; otherwise 0 ms | Prevents a jarring jump between datasets, without moving data for people who asked for less motion |
| Recent-innings window (Profile) | fixed at 20 | segmented control 5 / 10 / 20, one click | New control |
| Player search (Home) | below the fold | picker plus "Open profile" under the headline | Shorter path to the main task |

Gating:

- Press and hover motion live inside `@media (prefers-reduced-motion: no-preference)`. Hover also
  requires `(hover: hover) and (pointer: fine)`, so taps on touch screens don't leave a hover
  state behind.
- Only `transform`, `background-color` and `color` are transitioned; never `all`, never layout
  properties.
- The chart tween is read from a cookie (`rm`). A one-line script writes `rm=1` or `rm=0` from
  `matchMedia("(prefers-reduced-motion: reduce)")`. `motion_ok()` returns True only for `"0"`.
  A missing cookie counts as "reduce", so the first page load never animates.

Verified with Chrome DevTools Protocol emulation, on 7 charts:

| Emulated preference | Visit 1 | Visit 2 |
|---|---|---|
| reduce | 0 ms | 0 ms |
| no-preference | 0 ms (cookie not yet set) | 280 ms |

`tests/test_theme.py::test_motion_is_gated` checks that the press transition sits inside the
reduced-motion guard and that the stylesheet has no `transition: all` or `ease-in`.
