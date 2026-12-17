# Frontend review

The premium frontend overhaul of the Streamlit dashboard, 17 December 2026. It changes the
frontend only, still runs on Streamlit, and leaves the hosting platform, data and models
unchanged. The summary is in [`FRONTEND_FINAL_REPORT.md`](../../FRONTEND_FINAL_REPORT.md) at the
repository root.

| File | Contents |
|---|---|
| [SKILLS.md](SKILLS.md) | How the Taste Skill and Emil Kowalski's skills were verified, and what each invocation decided |
| [AUDIT.md](AUDIT.md) | Visual audit of the old interface (A1–A10) and what changed for each finding |
| [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) | Colour, type, spacing, shell, components, charts, motion, focus, Streamlit hooks |
| [INTERACTIONS.md](INTERACTIONS.md) | Press, hover and chart motion, and how reduced motion is respected |
| [ACCESSIBILITY.md](ACCESSIBILITY.md) | Contrast fixes, focus, reading order, checks run, what Streamlit doesn't allow |
| [PERFORMANCE.md](PERFORMANCE.md) | Before and after timings, server-side and in the browser |
| [REGRESSION.md](REGRESSION.md) | Test suite, lint, AppTest matrix, overflow and keyboard checks, untouched backend |
| [LIMITATIONS.md](LIMITATIONS.md) | What is still not right, and why |

## Screenshots

`screenshots/before/` (commit `4f6b62a`) and `screenshots/after/` (final code), each with
`desktop/` (1440 px, scaled to 960), `tablet/` (768 px, scaled to 640) and `mobile/` (390 px):
11 pages × 3 sizes × 2 = 66 JPEGs.

`compare/` has side-by-side desktop images for the pages that changed most: home, batting,
bowling, phases and models.
