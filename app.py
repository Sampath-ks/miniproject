"""Cricket Performance Analytics - Streamlit entry point.

Run from the project root:
    streamlit run app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.dashboard.bootstrap import ensure_artifacts  # noqa: E402
from src.dashboard.common import db_ready, sidebar_filters  # noqa: E402

st.set_page_config(page_title="Cricket Performance Analytics", page_icon="🏏", layout="wide")


@st.cache_resource(show_spinner="Preparing the database (first start only)...")
def _prepare() -> list[str]:
    return ensure_artifacts()


_prepare()

PAGES = PROJECT_ROOT / "dashboard"

pages = {
    "Overview": [
        st.Page(PAGES / "home.py", title="Home", icon=":material/home:", default=True),
    ],
    "Analysis": [
        st.Page(PAGES / "batting.py", title="Batting analysis", icon=":material/sports_cricket:"),
        st.Page(PAGES / "bowling.py", title="Bowling analysis", icon=":material/sports_baseball:"),
        st.Page(PAGES / "compare.py", title="Player comparison", icon=":material/compare_arrows:"),
        st.Page(PAGES / "matchups.py", title="Batter vs bowler", icon=":material/swords:"),
        st.Page(PAGES / "phases.py", title="Match phases", icon=":material/timelapse:"),
        st.Page(PAGES / "positions.py", title="Best batting position",
                icon=":material/format_list_numbered:"),
    ],
    "Machine learning": [
        st.Page(PAGES / "models.py", title="Model report", icon=":material/model_training:"),
    ],
}

nav = st.navigation(pages)
if db_ready():
    sidebar_filters()
    nav.run()
