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

from src.dashboard import theme  # noqa: E402
from src.dashboard.bootstrap import ensure_artifacts  # noqa: E402
from src.dashboard.common import (db_ready, filter_context, probe_reduced_motion,  # noqa: E402
                                  sidebar_filters)

# "auto": sidebar open on desktop, closed on phones so it never covers the page
st.set_page_config(page_title="Cricket Performance Analytics", layout="wide",
                   initial_sidebar_state="auto")
theme.inject_css()


@st.cache_resource(show_spinner="Preparing the database (first start only)...")
def _prepare() -> list[str]:
    return ensure_artifacts()


_prepare()

PAGES = PROJECT_ROOT / "dashboard"
pages = {
    "": [st.Page(PAGES / "home.py", title="Overview", default=True)],
    "Analysis": [
        st.Page(PAGES / "profile.py", title="Player profile"),
        st.Page(PAGES / "batting.py", title="Batting"),
        st.Page(PAGES / "bowling.py", title="Bowling"),
        st.Page(PAGES / "compare.py", title="Player comparison"),
        st.Page(PAGES / "matchups.py", title="Batter vs bowler"),
        st.Page(PAGES / "phases.py", title="Match phases"),
        st.Page(PAGES / "positions.py", title="Batting position"),
        st.Page(PAGES / "explorer.py", title="Player explorer"),
    ],
    "Machine learning": [st.Page(PAGES / "models.py", title="Model report")],
    "Reference": [st.Page(PAGES / "data.py", title="Data & methodology")],
}

theme.sidebar_brand()
nav = st.navigation(pages)
probe_reduced_motion()
if db_ready():
    f = sidebar_filters()
    st.session_state["context"] = filter_context(f)
    nav.run()
