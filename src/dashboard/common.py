"""Shared Streamlit helpers: DB connection, cached queries, filters, widgets."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Optional

import pandas as pd
import plotly.express as px
import streamlit as st

from src.analytics import queries
from src.analytics.queries import Filters
from src.config import config

DB_PATH: Path = config.processed_dir / "cricket.db"
MODEL_PATH: Path = config.processed_dir / "models" / "performance.joblib"

COMPETITION_LABELS = {"IPL": "IPL", "SMAT": "SMAT", "T20I": "India T20I"}
COMPETITION_COLORS = {"IPL": "#2563EB", "SMAT": "#F59E0B", "T20I": "#059669", "All": "#475569"}
PHASE_COLORS = {"powerplay": "#0EA5E9", "middle": "#8B5CF6", "death": "#EF4444"}
ACCENT = "#2563EB"


@st.cache_resource
def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, check_same_thread=False)
    return conn


@st.cache_resource(show_spinner="Loading prediction models (first start can take ~2 minutes)...")
def get_models():
    """The trained ModelBundle.

    Loads the saved model; if it is missing or cannot be unpickled here (e.g. a
    different scikit-learn version on the hosting server), retrains it from the
    database once and saves it. Returns None only if there is no database.
    """
    from src.machine_learning import models, position_model

    try:
        bundle = models.load(MODEL_PATH)
    except Exception:  # incompatible pickle -> retrain below
        bundle = None
    if bundle is None and DB_PATH.is_file():
        with sqlite3.connect(DB_PATH) as conn:
            bundle = models.train_all(conn)
            bundle.metrics["best_position"] = position_model.train(
                position_model.load_batting(conn)).metrics
        models.save(bundle, MODEL_PATH)
    return bundle


def models_missing_note() -> None:
    st.info("Prediction models are not trained yet. Run:")
    st.code("python scripts/train_models.py", language="powershell")


def db_ready() -> bool:
    if DB_PATH.is_file():
        return True
    st.error("The database has not been built yet.")
    st.code("python scripts/build_database.py", language="powershell")
    st.caption(f"Expected at {DB_PATH}")
    return False


@st.cache_data(show_spinner=False)
def run(query: str, *args, **kwargs):
    """Run ``queries.<query>(conn, *args)`` with Streamlit caching."""
    return getattr(queries, query)(get_conn(), *args, **kwargs)


# ---------------------------------------------------------------------------
# filters
# ---------------------------------------------------------------------------

def sidebar_filters() -> Filters:
    """Render the global filters in the sidebar and return them."""
    lo, hi = run("year_bounds")
    with st.sidebar:
        st.markdown("### Filters")
        comps = st.multiselect(
            "Competitions", options=list(COMPETITION_LABELS),
            default=list(COMPETITION_LABELS), format_func=COMPETITION_LABELS.get,
            key="flt_comps",
        )
        years = st.slider("Seasons (year)", lo, hi, (lo, hi), key="flt_years")
        indian = st.toggle("Indian players only", value=True, key="flt_indian",
                           help="Players who played SMAT or represented India in a T20I.")
        st.caption("Data: Cricsheet ball-by-ball. Afghanistan matches are not in the source.")
    f = Filters(competitions=tuple(comps) or tuple(COMPETITION_LABELS),
                year_from=years[0], year_to=years[1], indian_only=indian)
    st.session_state["filters"] = f
    return f


def current_filters() -> Filters:
    return st.session_state.get("filters", Filters())


def player_picker(label: str, f: Filters, role: str = "any", default: Optional[str] = None,
                  key: Optional[str] = None) -> Optional[int]:
    """Searchable player selectbox; returns player_id (or None if no players)."""
    df = run("players", f, role)
    if df.empty:
        st.warning("No players match the current filters.")
        return None
    ids = df["player_id"].tolist()
    names = dict(zip(df["player_id"], df["name"]))
    index = 0
    if key and st.session_state.get(key) in names:
        index = ids.index(st.session_state[key])
    elif default:
        match = df.index[df["name"] == default]
        if len(match):
            index = int(match[0])
    return st.selectbox(label, ids, index=index, format_func=names.get, key=key,
                        help="Type to search. Ordered by number of innings.")


def player_name(player_id: int) -> str:
    return get_conn().execute("SELECT name FROM players WHERE player_id = ?",
                              (player_id,)).fetchone()[0]


# ---------------------------------------------------------------------------
# display helpers
# ---------------------------------------------------------------------------

def fmt(value, digits: int = 2, dash: str = "-") -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return dash
    if isinstance(value, float):
        return f"{value:,.{digits}f}"
    return f"{value:,}"


def metric_row(items: list[tuple[str, object]]) -> None:
    cols = st.columns(len(items))
    for col, (label, value) in zip(cols, items):
        col.metric(label, value if isinstance(value, str) else fmt(value))


def style_fig(fig, height: int = 360):
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=40, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title=None),
        font=dict(size=13), hovermode="x unified",
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="rgba(148,163,184,0.25)")
    return fig


def bar(df: pd.DataFrame, x: str, y: str, color: Optional[str] = None, title: str = "",
        color_map: Optional[dict] = None, height: int = 360, **kw):
    fig = px.bar(df, x=x, y=y, color=color, title=title,
                 color_discrete_map=color_map or {}, text_auto=True, **kw)
    if color is None:
        fig.update_traces(marker_color=ACCENT)
    fig.update_traces(textposition="outside", cliponaxis=False)
    return style_fig(fig, height)


def table(df: pd.DataFrame, columns: dict, height: Optional[int] = None) -> None:
    """Show selected columns with friendly headers."""
    cols = [c for c in columns if c in df.columns]
    kwargs = {"height": height} if height else {}
    st.dataframe(df[cols].rename(columns=columns), hide_index=True, width="stretch", **kwargs)


def chart(fig) -> None:
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def empty_note(what: str = "data") -> None:
    st.info(f"No {what} for the selected filters.")
