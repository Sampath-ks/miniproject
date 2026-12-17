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
from src.dashboard import ui  # noqa: E402
from src.dashboard.common import (db_ready, filter_bar, filter_context,  # noqa: E402
                                  probe_reduced_motion)

st.set_page_config(page_title="Cricket Performance Analytics", layout="wide",
                   initial_sidebar_state="collapsed")
theme.inject_css()
ui.inject_shell_css()


@st.cache_resource(show_spinner="Preparing the database (first start only)...")
def _prepare() -> list[str]:
    return ensure_artifacts()


_prepare()

PAGES = PROJECT_ROOT / "dashboard"
# one flat row of short names in the top bar: every analysis one click away
pages = [
    st.Page(PAGES / "home.py", title="Overview", default=True),
    st.Page(PAGES / "profile.py", title="Players"),
    st.Page(PAGES / "compare.py", title="Compare"),
    st.Page(PAGES / "batting.py", title="Batting"),
    st.Page(PAGES / "bowling.py", title="Bowling"),
    st.Page(PAGES / "matchups.py", title="Matchups"),
    st.Page(PAGES / "phases.py", title="Phases"),
    st.Page(PAGES / "positions.py", title="Positions"),
    st.Page(PAGES / "explorer.py", title="Explorer"),
    st.Page(PAGES / "models.py", title="Models"),
    st.Page(PAGES / "data.py", title="Data"),
]

theme.sidebar_brand()
nav = st.navigation(pages, position="top")
probe_reduced_motion()
ui.shell()
if db_ready():
    f = filter_bar()
    st.session_state["context"] = filter_context(f)
    nav.run()
