"""Shared Streamlit helpers: DB connection, cached queries, filters, widgets."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Optional

import pandas as pd
import plotly.express as px
import streamlit as st

from src.analytics import queries
from src.dashboard import theme
from src.analytics.queries import Filters
from src.config import config

DB_PATH: Path = config.processed_dir / "cricket.db"
MODEL_PATH: Path = config.processed_dir / "models" / "performance.joblib"

COMPETITION_LABELS = {"IPL": "IPL", "SMAT": "SMAT", "T20I": "India T20I"}
COMPETITION_COLORS = theme.COMPETITION
PHASE_COLORS = theme.PHASE


@st.cache_resource
def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, check_same_thread=False)
    return conn


@st.cache_resource(show_spinner="Loading prediction models (first start can take a few minutes)...")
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
        st.markdown('<div class="pg-eyebrow" style="margin-top:.6rem">Filters</div>',
                    unsafe_allow_html=True)
        comps = st.multiselect(
            "Competitions", options=list(COMPETITION_LABELS),
            default=list(COMPETITION_LABELS), format_func=COMPETITION_LABELS.get,
            key="flt_comps",
        )
        years = st.slider("Seasons (year)", lo, hi, (lo, hi), key="flt_years")
        indian = st.toggle("Indian players only", value=True, key="flt_indian",
                           help="Players who played SMAT or represented India in a T20I.")
        meta = run("meta")
        updated = meta.get("downloaded_on")
        st.caption(f"Ball-by-ball data from Cricsheet"
                   f"{f', updated {updated}' if updated else ''}. Some matches are missing "
                   f"from the source; see Data & methodology.")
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


def metric_row(items: list[tuple]) -> None:
    """Stat tiles. Items are (label, value) or (label, value, note)."""
    theme.tiles([(i[0], i[1] if isinstance(i[1], str) else fmt(i[1]), *i[2:]) for i in items])


def style_fig(fig, height: int = 340, hover: str = "closest", legend: bool = True):
    fig.update_layout(template="cricket", height=height, hovermode=hover, showlegend=legend)
    return fig


def bar(df: pd.DataFrame, x: str, y: str, color: Optional[str] = None, title: str = "",
        color_map: Optional[dict] = None, height: int = 320, labels: bool = True,
        y_title: Optional[str] = None, **kw):
    """Vertical bars: one colour for a single series, entity colours otherwise."""
    fig = px.bar(df, x=x, y=y, color=color, title=title, color_discrete_map=color_map or {},
                 text_auto=".3~f" if labels else False, **kw)
    if color is None:
        fig.update_traces(marker_color=theme.SERIES[0])
    fig.update_traces(marker_line_width=0, textposition="outside", cliponaxis=False,
                      textfont=dict(color=theme.INK, size=12),
                      hovertemplate=f"%{{x}}<br><b>%{{y:,.2f}}</b><extra></extra>")
    fig.update_xaxes(title=None, type="category")
    fig.update_yaxes(title=y_title)
    return style_fig(fig, height, legend=color is not None and color != x)


def hbar(df: pd.DataFrame, x: str, y: str, title: str = "", height: int = 420,
         highlight: Optional[str] = None, fmt_spec: str = ".1f"):
    """Ranked horizontal bars (single series). ``highlight`` = y value to emphasise."""
    colors = [theme.SERIES[0] if (highlight is None or v == highlight) else theme.MUTED_MARK
              for v in df[y]]
    fig = px.bar(df, x=x, y=y, orientation="h", title=title, text_auto=fmt_spec)
    fig.update_traces(marker_color=colors, marker_line_width=0, textposition="outside",
                      cliponaxis=False, textfont=dict(color=theme.INK, size=12),
                      hovertemplate=f"%{{y}}<br><b>%{{x:{fmt_spec}}}</b><extra></extra>")
    fig.update_xaxes(title=None, showgrid=True, gridcolor=theme.GRID)
    fig.update_yaxes(title=None, gridcolor="rgba(0,0,0,0)", autorange="reversed")
    return style_fig(fig, height, legend=False)


def line(df: pd.DataFrame, x: str, y: str, color: Optional[str] = None, title: str = "",
         color_map: Optional[dict] = None, height: int = 320, y_title: Optional[str] = None,
         y_fmt: str = ",.1f"):
    fig = px.line(df, x=x, y=y, color=color, title=title, markers=True,
                  color_discrete_map=color_map or {})
    fig.update_traces(line=dict(width=2.2, shape="spline", smoothing=0.6),
                      marker=dict(size=8, line=dict(width=2, color=theme.SURFACE)),
                      hovertemplate=f"%{{x}}<br><b>%{{y:{y_fmt}}}</b><extra>%{{fullData.name}}</extra>")
    if color is None:
        fig.update_traces(line_color=theme.SERIES[0], marker_color=theme.SERIES[0])
    fig.update_xaxes(title=None, dtick=1 if df[x].dtype.kind in "iu" else None)
    fig.update_yaxes(title=y_title)
    return style_fig(fig, height, hover="x unified" if color else "closest",
                     legend=color is not None)


def donut(df: pd.DataFrame, names: str, values: str, title: str = "", height: int = 330,
          max_slices: int = 5, color_map: Optional[dict] = None):
    """Part-to-whole donut, largest first; the tail folds into 'Other'."""
    d = df.sort_values(values, ascending=False)
    if len(d) > max_slices:
        head, tail = d.iloc[:max_slices - 1], d.iloc[max_slices - 1:]
        d = pd.concat([head, pd.DataFrame({names: ["other"], values: [tail[values].sum()]})])
    colors = ([color_map.get(n, theme.MUTED_MARK) for n in d[names]] if color_map else
              [theme.SERIES[i] if n != "other" else theme.MUTED_MARK
               for i, n in enumerate(d[names])])
    fig = px.pie(d, names=names, values=values, hole=0.62, title=title)
    fig.update_traces(marker=dict(colors=colors, line=dict(color=theme.SURFACE, width=2)),
                      sort=False, direction="clockwise", rotation=90,
                      textinfo="percent", textfont=dict(color="#FFFFFF", size=12),
                      insidetextorientation="horizontal",
                      hovertemplate="%{label}<br><b>%{value}</b> (%{percent})<extra></extra>")
    fig.update_layout(legend=dict(orientation="v", y=0.5, yanchor="middle", x=1.02))
    return style_fig(fig, height)


def scatter(df: pd.DataFrame, x: str, y: str, size: str, hover_name: str, title: str = "",
            height: int = 440, x_title: str = "", y_title: str = "", text: Optional[str] = None):
    fig = px.scatter(df, x=x, y=y, size=size, hover_name=hover_name, title=title, text=text,
                     size_max=34)
    fig.update_traces(marker=dict(color=theme.SERIES[0], opacity=0.55,
                                  line=dict(width=1.5, color=theme.SURFACE)),
                      textfont=dict(color=theme.INK, size=11))
    fig.update_xaxes(title=x_title, showgrid=True, gridcolor=theme.GRID)
    fig.update_yaxes(title=y_title)
    return style_fig(fig, height, legend=False)


def table(df: pd.DataFrame, columns: dict, height: Optional[int] = None) -> None:
    """Show selected columns with friendly headers."""
    cols = [c for c in columns if c in df.columns]
    kwargs = {"height": height} if height else {}
    st.dataframe(df[cols].rename(columns=columns), hide_index=True, width="stretch", **kwargs)


def chart(fig, key: Optional[str] = None) -> None:
    """Render a Plotly figure. A stable ``key`` lets Plotly animate between states
    (e.g. when the player changes) instead of redrawing from scratch."""
    st.plotly_chart(fig, width="stretch", config=theme.PLOTLY_CONFIG, key=key)


def hchart(fig, key: str) -> None:
    """Horizontal bar chart in its own keyed container (stable identity across reruns)."""
    with st.container(key=f"hbar_{key}"):
        chart(fig, key=key)


def empty_note(what: str = "data") -> None:
    st.info(f"No {what} for the selected filters.")
