"""Cricket Performance Analytics and Visualization System - Minimal Phase 1 Dashboard.

Stage: Initial Setup / Dataset Inspection
Displays active configuration, real filesystem inventory, schema breakdown,
and dataset quality diagnostics without scanning data on every rerun.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

import streamlit as st

from src.config import config
from src.ingestion.inspect_dataset import DatasetInspector, human_readable_bytes

# Page configuration
st.set_page_config(
    page_title="Cricket Analytics System - Phase 1",
    page_icon="🏏",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom styling for a polished, modern look
st.markdown(
    """
    <style>
    .main-header {
        font-size: 2.2rem;
        font-weight: 700;
        color: #1E293B;
        margin-bottom: 0.2rem;
    }
    .sub-badge {
        display: inline-block;
        background: linear-gradient(135deg, #0284C7, #0369A1);
        color: white;
        padding: 0.25rem 0.75rem;
        border-radius: 9999px;
        font-size: 0.85rem;
        font-weight: 600;
        margin-bottom: 1rem;
    }
    .metric-card {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        padding: 1rem;
        margin-bottom: 1rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load_latest_report(report_path: Path) -> Optional[Dict[str, Any]]:
    """Load cached inspection report from disk without re-scanning files."""
    if not report_path.is_file():
        return None
    try:
        content = report_path.read_text(encoding="utf-8")
        return json.loads(content)
    except Exception as err:
        st.error(f"Error loading saved report: {err}")
        return None


def run_inspection(sample_size: int) -> Optional[Dict[str, Any]]:
    """Run inspection and save report to disk."""
    config.ensure_directories()
    inspector = DatasetInspector(dataset_dir=config.dataset_dir, sample_size=sample_size)
    report = inspector.inspect(compute_duplicates=True)
    report_file = config.reports_dir / "latest_inspection.json"
    report.save_json(report_file)
    # Clear Streamlit cache to load new report
    load_latest_report.clear()
    return report.to_dict()


def main() -> None:
    """Render the dashboard interface."""
    st.markdown('<div class="main-header">🏏 Cricket Performance Analytics System</div>', unsafe_allow_html=True)
    st.markdown(
        '<span class="sub-badge">Phase 1: Initial Setup & Dataset Inspection Foundation</span>',
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        **System Objective**: An interactive cricket analytics platform for historical match analysis
        across international and domestic cricket formats (T20, ODI, Test).
        
        This initial phase provides automated discovery, schema profiling, and data quality validation
        for the raw match JSON repository before proceeding to database ingestion and analytical modeling.
        """
    )

    st.divider()

    # Sidebar: Environment & Settings
    st.sidebar.header("⚙️ Configuration")
    st.sidebar.text(f"Dataset Root:\n{config.dataset_dir}")
    st.sidebar.text(f"Reports Path:\n{config.reports_dir}")
    st.sidebar.text(f"Default Sample Size: {config.default_sample_size}")

    dataset_available = config.is_dataset_available()
    if dataset_available:
        st.sidebar.success("Dataset directory found")
    else:
        st.sidebar.warning("Dataset directory missing")

    st.sidebar.markdown("---")
    st.sidebar.subheader("Run New Inspection")
    sample_input = st.sidebar.number_input(
        "Sample Size",
        min_value=5,
        max_value=500,
        value=config.default_sample_size,
        step=10,
    )

    if st.sidebar.button("Trigger Inspection", disabled=not dataset_available):
        with st.spinner("Analyzing dataset files and schemas..."):
            run_inspection(sample_input)
            st.sidebar.success("Inspection completed!")
            st.rerun()

    # Main area: load existing inspection report
    report_path = config.reports_dir / "latest_inspection.json"
    report_data = load_latest_report(report_path)

    if not dataset_available:
        st.warning(
            f"⚠️ **Dataset Directory Not Found**: `{config.dataset_dir}`\n\n"
            "Please ensure raw cricket JSON files are placed in `data/raw`, or set the "
            "`CRICKET_DATA_DIR` environment variable to your dataset path."
        )
        return

    if report_data is None:
        st.info(
            "ℹ️ No inspection report found on disk yet. Click **'Trigger Inspection'** in the sidebar "
            "or execute `python scripts/inspect_dataset.py` from your terminal."
        )
        return

    # Display Metrics Cards
    inv = report_data.get("inventory", {})
    parsing = report_data.get("parsing_sample", {})

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Discovered JSON Files", inv.get("total_json_files", 0))
    with col2:
        st.metric("Total Dataset Size", human_readable_bytes(inv.get("total_size_bytes", 0)))
    with col3:
        st.metric("Inspected Sample", f"{parsing.get('successfully_parsed', 0)} / {parsing.get('files_inspected', 0)}")
    with col4:
        schema_families = list(parsing.get("schema_family_counts", {}).keys())
        primary_schema = schema_families[0] if schema_families else "Unknown"
        st.metric("Primary Schema", primary_schema)

    st.markdown("### 📊 Inspection Insights")

    tab_inventory, tab_schema, tab_teams, tab_quality, tab_raw = st.tabs([
        "📂 File Inventory",
        "🔍 Schema & Formats",
        "🏟️ Teams & Competitions",
        "🛡️ Quality & Diagnostics",
        "📜 Raw Report",
    ])

    with tab_inventory:
        st.subheader("Filesystem Inventory Summary")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"- **Total Files Discovered:** {inv.get('total_discovered_files', 0)}")
            st.markdown(f"- **JSON Files:** {inv.get('total_json_files', 0)}")
            st.markdown(f"- **Non-JSON Files:** {inv.get('non_json_files', 0)}")
            st.markdown(f"- **Empty Files (0 Bytes):** {inv.get('empty_files_count', 0)}")
        with c2:
            st.markdown(f"- **Average File Size:** {human_readable_bytes(int(inv.get('avg_size_bytes', 0)))}")
            st.markdown(f"- **Min File Size:** {human_readable_bytes(inv.get('min_size_bytes', 0))}")
            st.markdown(f"- **Max File Size:** {human_readable_bytes(inv.get('max_size_bytes', 0))}")
            st.markdown(f"- **Extension Breakdown:** `{inv.get('extension_counts', {})}`")

        if inv.get("sample_discovered_paths"):
            st.markdown("**Sample Discovered File Paths:**")
            st.code("\n".join(inv["sample_discovered_paths"]), language="text")

    with tab_schema:
        st.subheader("Schema Structure & Match Formats")
        col_s1, col_s2 = st.columns(2)
        with col_s1:
            st.markdown("**Detected Schema Families:**")
            for fam, count in parsing.get("schema_family_counts", {}).items():
                st.write(f"- `{fam}`: **{count}** match file(s)")

            st.markdown("**Observed Match Formats:**")
            for mtype, count in parsing.get("observed_match_types", {}).items():
                st.write(f"- **{mtype}**: {count} file(s)")

        with col_s2:
            st.markdown("**Delivery & Innings Format Support:**")
            st.write(f"- Files with structured innings: **{parsing.get('files_with_innings', 0)}**")
            st.write(f"- Modern overs-based delivery structure: **{parsing.get('files_with_overs_format', 0)}**")
            st.write(f"- Legacy delivery structure: **{parsing.get('files_with_legacy_deliveries_format', 0)}**")
            st.write(f"- Player registry included: **{parsing.get('files_with_player_registries', 0)}**")
            st.write(f"- Match outcome present: **{parsing.get('files_with_outcome_data', 0)}**")

    with tab_teams:
        st.subheader("Observed Teams in Sample")
        teams = parsing.get("sample_teams", [])
        if teams:
            st.write(f"**Discovered {len(teams)} unique team names across sample:**")
            st.write(", ".join(teams))
        else:
            st.info("No team names detected in sampled files.")

        venues = parsing.get("sample_venues", [])
        if venues:
            st.markdown("**Sample Venues:**")
            st.write(", ".join(venues[:10]))

    with tab_quality:
        st.subheader("Data Quality & Integrity Diagnostics")
        malformed = parsing.get("malformed_json_count", 0)
        unreadable = parsing.get("unreadable_files_count", 0)
        empty = parsing.get("empty_json_count", 0)

        q1, q2, q3 = st.columns(3)
        q1.metric("Malformed JSON", malformed)
        q2.metric("Unreadable Files", unreadable)
        q3.metric("Empty Files", empty)

        dup_count = inv.get("confirmed_duplicate_files_count", 0)
        if dup_count > 0:
            st.warning(
                f"Identified {dup_count} duplicate files across "
                f"{inv.get('confirmed_duplicate_hash_groups', 0)} duplicate content groups."
            )
        else:
            st.success("No duplicate match files detected in current inventory.")

        st.markdown("**Known Facts & Observations:**")
        for fact in report_data.get("known_facts", []):
            st.markdown(f"- ✅ {fact}")

        st.markdown("**Limitations & Edge Cases:**")
        for limitation in report_data.get("unknowns_and_limitations", []):
            st.markdown(f"- ⚠️ {limitation}")

    with tab_raw:
        st.subheader("Complete Machine-Readable JSON Report")
        st.json(report_data)

    st.divider()
    with st.expander("🗺️ Project Roadmap & Next Steps"):
        st.markdown(
            """
            - **Phase 1 (Current)**: Filesystem inventory, schema discovery, quality diagnostics, test foundation.
            - **Phase 2 (Planned)**: Schema normalization & high-performance ingestion pipeline (Parquet / DuckDB / SQLite).
            - **Phase 3**: Cricket domain rules, dismissals, strike rates, economy rates, partnership analytics.
            - **Phase 4**: Interactive Plotly visualizations & multi-page Streamlit analytical dashboard.
            - **Phase 5**: Predictive machine-learning experiment for player/match performance.
            """
        )


if __name__ == "__main__":
    main()
