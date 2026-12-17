# Skill verification and use

Checked on 17 December 2026 in this Claude Code environment, before any frontend change.

## Taste Skill

| | |
|---|---|
| Plugin | `taste-skill@taste-skill`, enabled in user settings |
| Source | <https://github.com/Leonxlnx/taste-skill> (marketplace `taste-skill`) |
| Installed at | `C:\Users\sampa\.claude\plugins\cache\taste-skill\taste-skill\2.5.1` |
| Version / commit | 2.5.1 / `952435f63acece7d2fcb4b4d3c1786c1c43603e0` |
| Skills | `design-taste-frontend` |
| Invocable | yes: invoked as `/taste-skill:design-taste-frontend` in Phase 3 and again for this overhaul |
| Restart needed | no |

## Emil Kowalski's skills

| | |
|---|---|
| Plugin | `emil@emilkowalski`, enabled in user settings |
| Source | <https://github.com/emilkowalski/skills> (marketplace `emilkowalski`) |
| Installed at | `C:\Users\sampa\.claude\plugins\cache\emilkowalski\emil\1.0.0` |
| Version / commit | 1.0.0 / `8660acef2380863cd8a6f40febd208e4f396d0d2` |
| Skills in the repository (22) | animate, animate-expo, animation-performance, animation-vocabulary, apple-design, ask-emil, ask-sonner, break-ui, choreograph, emil-design-eng, find-animation-opportunities, fix-layout-shift, gestures, improve-animations, interrupt-ui, learn-taste, mobile-native, pick-ui-library, prototype, remove-animations, review-animations, write-swift |
| Offered for invocation (17) | all of the above except ask-emil, learn-taste, pick-ui-library, prototype and review-animations, which are present on disk but not in this session's invocable list |
| Invocable | yes: `emil:improve-animations` and `emil:animate` were invoked (below) |
| Restart needed | no |

## What was invoked, and what each decided

| Skill | When | Result |
|---|---|---|
| `taste-skill:design-taste-frontend` | Phase 3, and step C of this overhaul | Applied its system rules: one neutral interface with a single accent under about 3% of a screen (primary action, focus ring, position marks); one radius family ("sharp" 4/6/8 for data tools); spacing scale 4-64; labels 13 px / 500 sentence case; reading text 16 px at 7:1+; muted text 4.5:1+ for labels only; a figure never outgrows the headings; never a box inside a box; one way to do each thing; visible `:focus-visible` ring in the accent. Its marketing-site kit (photo heroes, dealt moments, hero entrances, card loops, the HTML gate) was **not** used: it targets company websites, and the brief rules out photographs, entrance animations and landing-page sections. |
| `emil:improve-animations` | Release review, 17 Dec | Audit: no keyframes, no hover motion; the 280 ms cubic-out chart tween is within budget and aids comprehension. One medium finding: the tween ignored reduced motion. |
| `emil:animate` | Step E of this overhaul | Decided three motions: button press scale(0.97) 100 ms `cubic-bezier(.23,1,.32,1)` (feedback, CSS transition, removed under reduced motion); link hover colour 150 ms `ease` gated to real pointers; chart tween kept at 280 ms but set to 0 for reduced motion (implemented with a cookie bridge). No entrance, stagger or hover-lift animations. |
