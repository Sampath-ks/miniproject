# Project progress

Branch: `feature/cricket-intelligence-overhaul` (local commits only; nothing pushed or merged).
Plan: [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md). Audit: [PROJECT_AUDIT.md](PROJECT_AUDIT.md).

| Phase | Status |
|---|---|
| 0. Audit and plan | Done, approved |
| 1. Data correctness and provenance | Done, awaiting review |
| 2. ML evaluation rebuild | Not started |
| 3. Design system | Not started |
| 4. Page redesign and chart fixes | Not started |
| 5. Features (profiles, explorer, form, heatmaps, CSV) | Not started |
| 6. Performance, CI, refresh script | Not started |
| 7. Tests and documentation | Not started |

## Phase 1: data correctness and provenance (16 December 2026)

### Done

- **Phase dismissals fixed (B2).**
  - A batter run out at the non-striker's end is now counted in that phase. Before, 1,040 such dismissals (3.9%) were missed.
  - This applies to both `batting_by_phase` and the phase leaderboard.
  - For Kohli, Rohit, Dhoni, Samson, Pandya, Jadeja, Suryakumar and Gill, the sum of phase outs now equals career outs exactly.
- **Fresh Cricsheet data.**
  - Downloaded, built into a separate database and compared with the old one: 0 regressions, 0 duplicates, integrity ok.
  - Only then installed. Adds SMAT 2026/27 (133 matches) and 3 India T20Is.
  - Report: [docs/data_refresh_2026-12-16.md](docs/data_refresh_2026-12-16.md).
- **Afghanistan (B1) explained.** Cricsheet's T20I archive has no Afghanistan matches at all. This is documented as a source gap, not patched.
- **Provenance.**
  - A new `meta` table records the schema version, build time, source, download date, URLs, and the first and last match.
  - The sidebar shows the data date.
- **New "Data & methodology" page.**
  - Sources and licence.
  - Matches per year.
  - A seasons table with partial seasons flagged.
  - Known gaps.
  - Every statistical definition.
  - Phase limits in rain-shortened matches, with counts.
  - The Indian-player definition and its limitation.
- **Batting position page.**
  - Relabelled "Best historical batting position".
  - Warns when the best position has fewer than 15 innings.
  - Explains its method and limits.
- **Match phases page.** Notes that phases are approximate in rain-shortened matches.
- **`scripts/compare_databases.py`.** A reusable before/after check for future data refreshes.
- **Models retrained** on the new data and `deploy/` repackaged (20.2 MB database, 1.2 MB model).

### Verification

| Check | Result |
|---|---|
| pytest | 59 passed (was 52; 7 new tests for phase dismissals, provenance and coverage) |
| AppTest, all 9 pages plus control interactions | 0 exceptions |
| Data comparison | 0 removed, 0 changed matches, 0 player regressions |
| Database integrity / foreign keys | ok / 0 violations |
| Model loads (model version 5) | yes |
| Deploy copy | decompresses, integrity ok, 2,360 matches, meta present |
| Data & methodology page | desktop (1440 px) screenshot reviewed, chart clipping fixed. On mobile (390 px) the sidebar opens over the content; this affects every page and is scheduled for Phase 4 |

### Rollback

- `data/processed/cricket_2026-12-10.db.bak`
- `data/raw_archive_2026-12-10/`
- `data/processed/models/performance_2026-12-10.joblib.bak`
- Each change is a separate local commit, so it can be reverted on its own.

### Known open items (planned for later phases)

- 20 players without a Cricsheet id: 19 are fielder-only; 1 has 37 balls batted. They are flagged, not merged.
- Model scores are not comparable with the previous run because the test set grew. Phase 2 rebuilds the evaluation.
- The chart-helper bugs on the other pages are not fixed yet (B3–B9: clipped axes, overlapping legend titles). Phase 4 fixes them.
