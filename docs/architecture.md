# Architectural Decisions & Phase 1 Design Foundation

## 1. Context & Architectural Overview

The **Cricket Performance Analytics and Visualization System** is structured as an end-to-end data science application. Cricket match data (particularly ball-by-ball events from sources like Cricsheet) is hierarchical, nested, and variable across formats (T20, ODI, Test) and eras.

Before constructing data transformation pipelines, database models, and dashboards, Phase 1 establishes the foundational data discovery and inspection toolset.

```
                           +--------------------------+
                           |  Raw Cricket JSON Files  |
                           |    (data/raw or external)|
                           +------------+-------------+
                                        |
                                        v
                       +----------------------------------+
                       |   src/ingestion/inspect_dataset  |
                       |  - Safe Filesystem Discovery     |
                       |  - Size & Duplicate Hashing      |
                       |  - Schema & Delivery Profiling   |
                       +----------------+-----------------+
                                        |
                    +-------------------+-------------------+
                    |                                       |
                    v                                       v
        +-----------------------+               +----------------------+
        | Console Summary &     |               | Minimal Streamlit UI |
        | reports/latest_*.json |               | (app.py Dashboard)   |
        +-----------------------+               +----------------------+
```

## 2. Key Design Decisions

### Decision 1: Pure Standard Library for Core Inspection
- **Choice**: Implemented `src/config.py` and `src/ingestion/inspect_dataset.py` using Python's standard library (`pathlib`, `json`, `hashlib`, `os`, `dataclasses`, `logging`, `collections`, `argparse`).
- **Rationale**: Keeps the core inspection engine lightweight, dependency-free, portable, and fast. Heavy analytics frameworks (Pandas, DuckDB, Plotly) are introduced only when transformation pipelines actually require them.

### Decision 2: Decoupled CLI, Core Logic, and UI
- **Choice**: The inspection logic resides in `src/ingestion/inspect_dataset.py`. `scripts/inspect_dataset.py` is a thin CLI wrapper, and `app.py` is a consumer that reads cached reports.
- **Rationale**: Decoupling prevents dashboard performance degradation (Streamlit does not re-scan hundreds of JSON files on every rerun) and enables automated batch jobs or CI/CD pipelines to run inspections independently.

### Decision 3: Deterministic & Non-Destructive Sampling
- **Choice**: Sample selection sorts paths and selects items with uniform strides across the collection. Safe parsing isolates corrupted or empty files without halting.
- **Rationale**: Real datasets often contain edge cases (corrupt downloads, zero-byte files, differing top-level structures). Non-destructive inspection protects the raw data while recording explicit error diagnostics.

### Decision 4: Efficient Duplicate Detection
- **Choice**: Two-tiered detection: first group files by exact byte size. Only files sharing exact byte sizes are hashed using a fast hash (size + head + tail bytes).
- **Rationale**: Avoids reading gigabytes of data into memory, completing duplicate analysis in milliseconds even on large collections.

## 3. Road Ahead
- **Phase 2**: High-performance normalized storage engine selection (DuckDB vs SQLite vs Parquet) and ingestion parser for ball-by-ball deliveries.
- **Phase 3**: Cricket rules engine (legal deliveries, extras, dismissals, strike rate, economy rate, bowler economy).
- **Phase 4**: Plotly interactive visualizations and Streamlit analytical views.
- **Phase 5**: Predictive machine learning model for match/player performance.
