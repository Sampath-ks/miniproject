# Report Validation Record

This file is not part of the report. It records how the content of `Project_Report.pdf` /
`Project_Report.docx` was checked against the project itself. It also lists every point where the
reference document disagreed with the code.

- **Reference document:** `mini_project_report_collection_checklist (1).pdf` (4 pages). It is a
  collection checklist for an "AI Cricket Analytics" project, not an earlier draft of the report.
- **Order of trust used:** first, the source code and behaviour that was run and checked; then
  tests and configuration; then the project documentation; last, the reference PDF.
- **Verification date:** 19 December 2026, branch `feature/cricket-intelligence-overhaul` (commit
  `ddecf12`). No application source file was changed to produce the report.

---

## 1. Incorrect or outdated information in the reference PDF

| # | Reference PDF says / assumes | What the project actually does | Evidence |
|---|---|---|---|
| 1 | The data are JSON files ("number of JSON files", "relevant JSON fields", "how JSON files are parsed") | The database is built from Cricsheet **csv2 CSV** archives, in a modern layout (one deliveries file and one info file per match) and a legacy layout (one file per match). JSON is used only by the Phase 1 inspection tool, which is not part of the build. | `src/ingestion/cricsheet_reader.py`, `scripts/build_database.py`, `src/config.py` (`SOURCES`); JSON only in `src/ingestion/inspect_dataset.py` |
| 2 | Confirm IPL, India men's T20I, SMAT and the T20 World Cup "individually", as four competitions | The database has **three** competitions: IPL, SMAT and T20I. The T20 World Cup archive is a source folder. Its India matches are stored as T20Is (45 of the 289 T20Is), and duplicates are removed by match id. | `competitions` table (3 rows); `SOURCES` in `src/config.py`; build deduplication by file stem |
| 3 | Project called "AI Cricket Analytics" | The README title is "Cricket Performance Analytics". The report uses this title, with the subtitle "A Unified Ball-by-Ball Analytics and Forecasting Dashboard for Indian T20 Cricket". | `README.md` |
| 4 | Template assumes an Overleaf/LaTeX VTU template (`variables.tex`, `references.bib`, XeLaTeX) | No Overleaf project exists in the repository. The brief asked for PDF and DOCX, so the report was produced from Python sources. Section 13 of the checklist does not apply. | Repository contents |
| 5 | Chapter numbering: Requirements as Ch 3, Design Ch 4, Methodology Ch 5, Implementation Ch 6, Testing Ch 7, Results Ch 8 | The brief's nine-chapter structure was followed instead. Methodology and implementation form Ch 6, and results and testing form Ch 7. | Report brief |
| 6 | Implied "AI" emphasis | The project is mostly descriptive statistics plus one gradient-boosting forecaster and one best-position classifier. The report labels which parts are machine learning and which are not, as the checklist itself requires. | `src/machine_learning/` |

## 2. Wrong claims found in the project's own documents (not used in the report)

| Document | Claim | Verified value |
|---|---|---|
| `README.md` line 92 | "pytest suite (167 tests)" | **171** tests, all passing, run on 19 Dec 2026 in 42.9 s with no skips (the real database was present). |
| `docs/architecture.md` | Shows "Raw Cricket JSON Files" feeding the app, and says Plotly and pandas come later | Outdated Phase 1 design. The build reads CSV, and the app no longer renders Plotly (see below). It was not used as a source. |
| `requirements.txt`, `src/dashboard/common.py`, `theme.py` | Plotly is a dependency, and `chart()` / `hchart()` helpers call `st.plotly_chart` | No page calls `chart()` or `hchart()`. Every chart on screen is a custom JavaScript component (components v2). The report does not list Plotly as a charting technology in use. |

## 3. Corrections made while drafting (claims that were checked and changed)

- **Count of analytics functions.** The first draft said 37. The correct figure is **33 public
  functions**: 29 in `queries.py` and 4 in `form.py` / `grids.py`.
- **Where forecasts appear.** Forecasts are shown **only on the Compare page**. The Positions page
  shows the best batting position taken from history, not the model's recommendation. The Models
  page shows the evaluation.
- **Validation.** `validation.check_match` only reports problems; it does not drop data. It runs
  from `scripts/load_raw.py`. The build itself skips only unreadable files (which are logged) and
  matches without exactly two teams. The report says exactly this.
- **Strike rate.** The model is better than last-10 form on all four targets. Against the career
  average it is **slightly worse** for strike rate (20.344 vs 20.046) and equal for wickets. The
  report states this openly and does not claim the model wins on every target.
- **Best-position model.** It is not used. Its top-1 accuracy is 0.311, below the most-used position
  (0.423), the highest position (0.34) and random choice (0.371). The report presents it as a
  negative result.
- **Database sizes.** 63.9 MB on disk (63,885,312 bytes); the compressed deployment copy is 20.2 MB
  (20,244,477 bytes).

## 4. Information removed or not reported as implemented

The following were left out on purpose, because the code does not implement them or the
checklist only suggested them:

- Live scores, ball-by-ball streaming, match-result prediction, team selection advice, and women's
  cricket. These appear only as scope exclusions or future work.
- Any accuracy, precision or recall figure for a classifier other than the best-position model.
- A per-test table with "test ID / input / expected / actual" for all 171 tests. The report gives
  the count per test file and three named scorecard checks instead of inventing individual test
  cases.
- Black-box and white-box testing presented as separate formal phases. These were never run as
  such, so the report describes the automated pytest suite, the scorecard comparisons and the
  2026-12-19 audit as they are.
- Pseudocode and code excerpts. They were left out to fit the 19–22 page limit; the equations and
  flowcharts carry the logic instead.
- A deployment URL. `README.md` gives `https://cricket-performance.streamlit.app`, but the live
  site was not opened during verification, so the report does not cite it.

## 5. Missing information added (not in the reference PDF)

- Exact dataset figures queried from `data/processed/cricket.db`:
  - 2,360 matches: IPL 1,243, SMAT 828, T20I 289.
  - 552,376 deliveries, 2,738 players, 1,802 of them Indian.
  - 2,313 matches with a result, 27 ties, 20 no results, 39 decided by D/L.
  - Row counts for all 11 tables.
- The definition of "Indian player" (`INDIAN_PLAYERS_SQL`) and its limitation.
- Rolling-origin evaluation, test seasons 2020–2026. Mean absolute error compared with four
  baselines for all four targets, Spearman correlation for runs, and coverage of the 80 percent
  intervals by season. Source: the evaluation stored with `data/processed/models/performance.joblib` and `src/machine_learning/evaluation.py`, `intervals.py`, `position_model.py`.
- Known coverage gaps:
  - No T20I matches against Afghanistan.
  - SMAT seasons 2016/17 and 2025/26 absent, and 2024/25 with only 8 matches.
- The 2026-12-19 audit results:
  - axe: 0 violations on desktop, 2 issues on mobile.
  - p95 frame time within 16.7 ms on desktop.
  - CSV downloads: 15 of 15 succeeded.
- The three published-scorecard checks (Kohli IPL 2016, McCullum 158*, Rohit Sharma 118), with
  ESPNcricinfo as reference [16].

## 6. Source files used for verification

| Area | Files |
|---|---|
| Configuration and sources | `src/config.py`, `requirements.txt`, `.github/workflows/ci.yml` |
| Ingestion and build | `src/ingestion/cricsheet_reader.py`, `src/ingestion/validation.py`, `scripts/build_database.py`, `scripts/load_raw.py`, `scripts/refresh.py`, `src/database/` (schema) |
| Analytics | `src/analytics/queries.py`, `common.py`, `form.py`, `grids.py` |
| Machine learning | `src/machine_learning/` (`features.py`, `models.py`, `evaluation.py`, `intervals.py`, `position_model.py`), `scripts/train_models.py`, `data/processed/models/performance.joblib` |
| Dashboard | `app.py`, `src/dashboard/` (`common.py`, `blocks.py`, `ui.py`, `theme.py`, `web/` custom components) |
| Deployment | `deploy/cricket.db.gz`, `deploy/performance.joblib`, `src/dashboard/bootstrap.py`, `scripts/package_for_deploy.py` |
| Tests | `tests/` (15 files, 171 tests), the pytest run of 19 Dec 2026, `ruff check` |
| Data | SQL queries against `data/processed/cricket.db` (table counts, competition date ranges, results) |
| Docs (cross-checked only) | `README.md`, `docs/architecture.md`, `docs/data_refresh_2026-12-16*.md`, `docs/frontend-review/` |
| Screenshots | Captured from the running app (`streamlit run app.py`, port 8620) at 1440 × 900 and on mobile |

## 7. Assumptions and unresolved items

**Placeholders the student must fill in.** They appear on the title page, in the running header
and in the footer:

- `[Student Name 1–4]`, `[USN 1–4]`
- `[Guide Name]`, `[Designation]`
- `[Department Name]`, `[College Name]`, `[University Name]`, `[City]`
- `[Academic Year]`, `[Degree Name]`, `[Branch Name]`
- `[College Logo]`

**Not provided.** Coordinator, Head of Department and Principal details, and a certificate or
declaration page. Add these if the department requires them.

**References.**

- ESPNcricinfo [16] has no recorded access date; add one when you check the pages.
- The Cricsheet download date (16 Dec 2026) comes from `docs/data_refresh_2026-12-16.md`.

**Development hardware.** Taken from the machine the project was built on: i5-13450HX, 15.7 GB
RAM, Windows 11 Home.

**DOCX layout.**

- The DOCX uses Word's "1.5 lines" spacing, which is slightly taller than the PDF's 1.5
  line-height, so its diagrams are drawn at 85 percent size.
- Both files are 22 pages, but some sections start one page apart. For example, Chapter 6 starts on
  page 11 in the PDF and page 10 in the DOCX.
- Each file's contents page matches its own pagination. The DOCX contents page was refreshed and
  saved by Word itself.

## 8. Final checklist

| Check | Status |
|---|---|
| PDF page count within 19–22 | ✅ 22 (title, abstract i, contents ii, body 1–19) |
| DOCX page count within 19–22 (pagination by Microsoft Word) | ✅ 22 |
| A4; margins L 1.25 in, T/B/R 1 in | ✅ both files |
| Times New Roman; body 12 pt, chapter headings 16 pt bold, section headings 14 pt bold | ✅ |
| 1.5 line spacing, justified body text | ✅ |
| Header, footer and page numbers (roman for front matter, arabic for the body) | ✅ |
| Contents page numbers match the pages | ✅ PDF: two passes with text search; DOCX: refreshed by Word |
| All 9 chapters in the brief's order and titles | ✅ |
| Every figure and table numbered, captioned and referred to in the text | ✅ 11 figures (one a six-panel screenshot grid), 6 tables, all auto-numbered |
| Diagrams: architecture, DFD level 0 and level 1, use case, ER, flowcharts | ✅ built from the code, SVG plus PNG in `assets/` |
| Screenshots are real captures of the running app with real data | ✅ |
| Charts plot only metrics from the saved evaluation | ✅ |
| Each of the 16 IEEE references is real and cited in the text | ✅ (citation check in `build/common.py`) |
| No unimplemented feature described as done | ✅ (section 4) |
| No invented metric or test result | ✅ (every figure traced to the database, the evaluation report or the test run) |
| Placeholders clearly marked in square brackets | ✅ |
| Application source code unchanged | ✅ (`git status` shows only `project-report/` as new) |

## 9. How to rebuild

```bash
# from project-report/build, with python-docx, pypdf, pymupdf and Node.js available
python render_pdf.py        # -> ../Project_Report.pdf (two passes for the contents page)
python render_docx.py       # -> ../Project_Report.docx
powershell -File finalise_docx.ps1 <absolute path to ../Project_Report.docx>   # Word refreshes the contents and saves
```

`content.py` holds all of the report text. `assets/` holds the figures (SVG source plus PNG) and the
screenshots.
