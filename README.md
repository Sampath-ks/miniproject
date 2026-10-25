# Cricket Performance Analytics and Visualization System

A student-level Data Science project designed to analyze, profile, and visualize historical cricket match data across international and domestic formats (T20, ODI, Test).

---

## 1. Project Overview

Cricket match datasets (such as ball-by-ball records from Cricsheet) are rich, hierarchical, and deeply nested. This application aims to provide:
- Comprehensive player, batting, and bowling analytics.
- Team, match, and venue intelligence.
- Head-to-head player comparisons with interactive Plotly graphics.
- Predictive machine learning experiments for player/match performance.
- Automated data quality and integrity profiling.

---

## 2. Current Implementation Status

**Current Stage**: `Phase 1: Initial Setup & Dataset Inspection Foundation`

In this initial phase, we have implemented the non-destructive discovery and inspection foundation without jumping prematurely to database schemas or analytics models:
- [x] Centralized, decoupled configuration module with reliable path resolution (`src/config.py`).
- [x] Standard-library `.env` parser avoiding unnecessary third-party dependencies.
- [x] Safe, non-destructive recursive dataset inspection engine (`src/ingestion/inspect_dataset.py`).
- [x] Deterministic sampling and schema profiling (identifying format, delivery layout, player registries, outcomes).
- [x] High-efficiency two-tiered duplicate file detection (size grouping followed by fast header/footer hashing).
- [x] Command-line interface with custom sampling, output targets, and error handling (`scripts/inspect_dataset.py`).
- [x] Minimal, decoupled Streamlit dashboard (`app.py`) displaying real inspection metrics without re-scanning files on rerun.
- [x] Automated pytest test suite covering all edge cases, synthetic malformed/empty files, and path resolution (`tests/`).

---

## 3. Prerequisites

- **Python**: Version `3.10` or higher (`python --version`)
- **Operating System**: Windows (PowerShell) / Linux / macOS
- **Git**: For version control

---

## 4. Virtual Environment Setup & Installation

Follow these exact steps in **Windows PowerShell**:

```powershell
# 1. Navigate to the project root
cd D:\coding\mini_project

# 2. Create the virtual environment
python -m venv .venv

# 3. Activate the virtual environment
.\.venv\Scripts\Activate.ps1

# 4. Install the minimal dependencies for Phase 1
python -m pip install -r requirements.txt
```

> **Note on Dependencies**: Only `pytest` and `streamlit` are installed for Phase 1. Heavy analytics and machine-learning libraries (`pandas`, `numpy`, `scikit-learn`, `plotly`, `duckdb`) will be introduced in subsequent phases as their respective pipelines are built.

---

## 5. Dataset Configuration

The system does not hardcode local paths. You can point the application to any cricket JSON folder using an environment variable or a local `.env` file.

1. Copy the example configuration template:
   ```powershell
   Copy-Item .env.example .env
   ```

2. Edit `.env` to match your raw dataset directory:
   ```ini
   # Relative to project root:
   CRICKET_DATA_DIR=data/raw

   # Or an external directory on your machine:
   # CRICKET_DATA_DIR=D:/cricket_data/tests_json

   # Reports output directory:
   CRICKET_REPORTS_DIR=reports

   # Default inspection sample size:
   CRICKET_INSPECT_SAMPLE_SIZE=50
   ```

---

## 6. Running Dataset Inspection (CLI)

The inspection utility discovers JSON files, assesses file sizes, checks for duplicates, and inspects a sample of files for schema variations.

```powershell
# Inspect configured dataset directory with default sample size:
python scripts/inspect_dataset.py

# Inspect an external directory with a custom sample size:
python scripts/inspect_dataset.py --data-dir "D:\chrome_downloads\sat_json" --sample-size 100

# Specify custom report output file:
python scripts/inspect_dataset.py --output reports/custom_inspection.json

# Perform fast inventory scan without parsing JSON contents:
python scripts/inspect_dataset.py --inventory-only
```

---

## 7. Running the Automated Test Suite

Run unit tests using pytest:

```powershell
python -m pytest -q
```

Tests run completely in isolation using synthetic fixtures and temporary directories. They do not depend on the actual raw cricket dataset being present.

---

## 8. Launching the Streamlit Application

Start the Phase 1 interactive dashboard:

```powershell
streamlit run app.py
```

The application will launch in your browser (typically at `http://localhost:8501`) and display:
- Real filesystem inventory counts (total files, storage size, min/max file sizes).
- Schema family breakdown (`cricsheet_modern_overs`, `cricsheet_legacy_deliveries`, etc.).
- Formats discovered (T20, ODI, Test).
- Discovered team names and venues.
- Data quality diagnostics (empty files, malformed JSON, potential duplicates).

---

## 9. Expected Output Files

Running inspection generates a machine-readable JSON report:
- `reports/latest_inspection.json`: Contains full inventory statistics, schema distributions, error diagnostics, and timestamps.

---

## 10. Known Limitations

1. **Sampling vs. Complete Scan**: The schema inspection analyzes a representative sample (default: 50 files) to keep execution fast. Rare schema anomalies in uninspected files will only surface during complete ingestion.
2. **Format Variations**: Older Cricsheet match files (pre-2020) structure deliveries as flat lists, whereas modern versions structure them by overs. Ingestion in Phase 2 must accommodate both variants.
3. **Multi-Day Match Incompleteness**: Incomplete or abandoned matches may have fewer innings than expected for the match format.

---

## 11. Planned Next Phase (Phase 2)

- **Database Engine Selection**: Benchmarking DuckDB vs. SQLite vs. Parquet for ball-by-ball cricket queries.
- **Normalized Ingestion Pipeline**: Parsing match metadata, teams, players, innings, and ball-by-ball delivery events into structured tables.
- **Deduplication & Integrity Enforcement**: Handling duplicate match IDs and corrupt records during bulk load.
