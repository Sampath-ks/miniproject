"""Shared Streamlit helpers: DB connection, cached queries, filters, widgets."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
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


def connect() -> sqlite3.Connection:
    """A new read-only connection. Opened per cache miss and closed after use:
    opening costs about 0.06 ms, and unlike one shared connection it does not
    make concurrent sessions queue behind each other (audit A3: 8 concurrent
    sessions took 3.7 s on a shared connection, 1.1 s with their own)."""
    return sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)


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
    theme.state("warning", "Prediction models are not trained yet. Run:")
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
    with closing(connect()) as conn:
        return getattr(queries, query)(conn, *args, **kwargs)


# ---------------------------------------------------------------------------
# filters
# ---------------------------------------------------------------------------

def filter_bar() -> Filters:
    """The global filters, compact: what is in force as one line of text, and a
    Filters popover to change it. Same widget keys as before, so every page and
    test reads them unchanged."""
    lo, hi = run("year_bounds")
    with st.container(key="ci_filterbar", horizontal=True, vertical_alignment="center",
                      gap="small"):
        ctx = st.empty()
        with st.popover("Filters", key="ci_filters"):
            comps = st.pills(
                "Competitions", options=list(COMPETITION_LABELS), selection_mode="multi",
                default=list(COMPETITION_LABELS), format_func=COMPETITION_LABELS.get,
                key="flt_comps",
            )
            years = st.slider("Seasons", lo, hi, (lo, hi), key="flt_years")
            indian = st.toggle("Indian players only", value=True, key="flt_indian",
                               help="Players who played SMAT or represented India in a T20I.")
            meta = run("meta")
            updated = meta.get("downloaded_on")
            st.caption(f"Ball-by-ball data from Cricsheet"
                       f"{f', updated {updated}' if updated else ''}. Some matches are missing "
                       f"from the source; see Data & methodology.")
    f = Filters(competitions=tuple(c for c in COMPETITION_LABELS if c in (comps or ()))
                or tuple(COMPETITION_LABELS),
                year_from=years[0], year_to=years[1], indian_only=indian)
    names = ", ".join(COMPETITION_LABELS[c] for c in f.competitions)
    span = str(f.year_from) if f.year_from == f.year_to else f"{f.year_from}\u2013{f.year_to}"
    ctx.markdown(f'<p class="ci-ctx"><b>{names}</b><span>{span}</span>'
                 f'<span>{"Indian players" if f.indian_only else "All players"}</span></p>',
                 unsafe_allow_html=True)
    st.session_state["filters"] = f
    return f


def filter_context(f: Filters) -> list[str]:
    """The filters in force as short HTML-safe phrases for the page header."""
    import html

    dot, dash = " \u00b7 ", "\u2013"
    comps = html.escape(dot.join(COMPETITION_LABELS.get(c, c) for c in f.competitions))
    years = str(f.year_from) if f.year_from == f.year_to else f"{f.year_from}{dash}{f.year_to}"
    return [f"<b>{comps}</b>", f"<b>{years}</b>",
            "Indian players" if f.indian_only else "All players"]


def current_filters() -> Filters:
    return st.session_state.get("filters", Filters())


def player_picker(label: str, f: Filters, role: str = "any", default: Optional[str] = None,
                  key: Optional[str] = None) -> Optional[int]:
    """Searchable player selectbox; returns player_id (or None if no players)."""
    df = run("players", f, role)
    if df.empty:
        theme.state("empty", "No players match the current filters.")
        return None
    ids = df["player_id"].tolist()
    names = dict(zip(df["player_id"], df["name"]))
    index = 0
    goto = st.session_state.pop(f"{key}__goto", None) if key else None
    if goto in names:   # sent here from another page (e.g. the Overview player search)
        st.session_state.pop(key, None)
        index = ids.index(goto)
    elif key and st.session_state.get(key) in names:
        index = ids.index(st.session_state[key])
    elif default:
        match = df.index[df["name"] == default]
        if len(match):
            index = int(match[0])
    return st.selectbox(label, ids, index=index, format_func=names.get, key=key,
                        help="Type to search. Ordered by number of innings.")


def open_player(page: str, key: str, player_id: int) -> None:
    """Switch to ``page`` with its player picker (``key``) set to ``player_id``."""
    st.session_state[f"{key}__goto"] = player_id
    st.switch_page(page)


@st.cache_data(show_spinner=False)
def player_name(player_id: int) -> str:
    with closing(connect()) as conn:
        return conn.execute("SELECT name FROM players WHERE player_id = ?",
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


HEADROOM = 1.16        # space above the tallest bar for its value label
HBAR_HEADROOM = 1.3    # horizontal labels need more: they sit beside narrow, side-by-side charts


def style_fig(fig, height: int = 340, hover: str = "closest", legend: bool = True):
    """Apply the house template. The title sits in the top margin and the legend
    (no title) sits between the title and the plot, so the two never overlap."""
    fig.update_layout(template="cricket", height=height, hovermode=hover, showlegend=legend,
                      legend_title_text="",
                      margin=dict(l=8, r=16, t=76 if legend else 52, b=8))
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    return fig


def _is_year(s: pd.Series) -> bool:
    return s.name == "year" or (s.dtype.kind in "iu" and s.between(1900, 2100).all())


def year_axis(fig, years: pd.Series) -> None:
    """Years as numbers on a linear axis, never rotated: a tick every 1, 2 or 5 years."""
    lo, hi = int(years.min()), int(years.max())
    span = hi - lo
    step = 1 if span <= 6 else 2 if span <= 10 else 5   # about 6 ticks at most: never rotated
    fig.update_xaxes(type="linear", tickformat="d", dtick=step, tick0=lo - lo % step,
                     range=[lo - 0.6, hi + 0.6])


def _headroom(fig, axis: str, values: pd.Series, room: float = HEADROOM) -> None:
    top = pd.to_numeric(values, errors="coerce").max()
    if pd.notna(top) and top > 0:
        (fig.update_yaxes if axis == "y" else fig.update_xaxes)(range=[0, top * room])


def bar(df: pd.DataFrame, x: str, y: str, color: Optional[str] = None, title: str = "",
        color_map: Optional[dict] = None, height: int = 320, labels: bool = True,
        y_title: Optional[str] = None, fmt_spec: str = ",.2~f", **kw):
    """Vertical bars: one colour for a single series, entity colours otherwise.
    Grouped or stacked bars pass ``barmode``. Value labels get headroom above the
    tallest bar; a year column becomes a numeric axis."""
    fig = px.bar(df, x=x, y=y, color=color, title=title, color_discrete_map=color_map or {},
                 text_auto=fmt_spec if labels else False, **kw)
    if color is None:
        fig.update_traces(marker_color=theme.SERIES[0])
    if df[x].nunique() <= 3 and kw.get("barmode") != "group":
        fig.update_layout(bargap=0.55)   # two or three bars: slimmer, not half-page blocks
    series = color is not None and color != x
    extra = "%{fullData.name}" if series else ""
    fig.update_traces(marker_line_width=0, textposition="outside", cliponaxis=False,
                      textfont=dict(color=theme.INK, size=12),
                      hovertemplate=f"%{{x}}<br><b>%{{y:{fmt_spec}}}</b><extra>{extra}</extra>")
    if _is_year(df[x]):
        year_axis(fig, df[x])
    else:
        fig.update_xaxes(type="category")
    fig.update_xaxes(title=None)
    fig.update_yaxes(title=y_title)
    if labels and kw.get("barmode") != "stack":
        _headroom(fig, "y", df[y])
    return style_fig(fig, height, legend=series)


def hbar(df: pd.DataFrame, x: str, y: str, title: str = "", height: int = 420,
         highlight: Optional[str] = None, fmt_spec: str = ".1f"):
    """Ranked horizontal bars (single series). ``highlight`` = y value to emphasise."""
    colors = [theme.SERIES[0] if (highlight is None or v == highlight) else theme.MUTED_MARK
              for v in df[y]]
    fig = px.bar(df, x=x, y=y, orientation="h", title=title, text_auto=fmt_spec)
    fig.update_traces(marker_color=colors, marker_line_width=0, textposition="outside",
                      cliponaxis=False, textfont=dict(color=theme.INK, size=12),
                      hovertemplate=f"%{{y}}<br><b>%{{x:{fmt_spec}}}</b><extra></extra>")
    fig.update_xaxes(title=None, showgrid=True, gridcolor=theme.GRID, nticks=4)
    fig.update_yaxes(title=None, gridcolor="rgba(0,0,0,0)", autorange="reversed")
    _headroom(fig, "x", df[x], HBAR_HEADROOM)
    return style_fig(fig, height, legend=False)


def share_bars(df: pd.DataFrame, names: str, values: str, *, title: str = "",
               color_map: Optional[dict] = None, order: Optional[list] = None,
               max_rows: int = 6):
    """Part-to-whole as ranked horizontal bars of percentages (replaces donuts):
    largest first unless ``order`` is given; the tail folds into 'other'."""
    d = df[[names, values]].copy()
    if order:
        d = d.set_index(names).reindex([o for o in order if o in set(d[names])]).reset_index()
    else:
        d = d.sort_values(values, ascending=False)
        if len(d) > max_rows:
            head, tail = d.iloc[:max_rows - 1], d.iloc[max_rows - 1:]
            d = pd.concat([head, pd.DataFrame({names: ["other"], values: [tail[values].sum()]})])
    total = d[values].sum() or 1
    d["share"] = 100 * d[values] / total
    colors = [theme.MUTED_MARK if n == "other" else
              (color_map or {}).get(n, theme.SERIES[0]) for n in d[names]]
    fig = px.bar(d, x="share", y=names, orientation="h", title=title, custom_data=[values],
                 text=[f"{v:.0f}%" for v in d["share"]])
    fig.update_traces(marker_color=colors, marker_line_width=0, textposition="outside",
                      cliponaxis=False, textfont=dict(color=theme.INK, size=12),
                      hovertemplate="%{y}<br><b>%{customdata[0]:,}</b> (%{x:.1f}%)<extra></extra>")
    fig.update_xaxes(title=None, showgrid=True, gridcolor=theme.GRID, ticksuffix="%")
    fig.update_yaxes(title=None, type="category", gridcolor="rgba(0,0,0,0)",
                     autorange="reversed")
    _headroom(fig, "x", d["share"])
    return style_fig(fig, 70 + 40 * len(d), legend=False)


def line(df: pd.DataFrame, x: str, y: str, color: Optional[str] = None, title: str = "",
         color_map: Optional[dict] = None, height: int = 320, y_title: Optional[str] = None,
         y_fmt: str = ",.1f"):
    """Straight segments between seasons (a curve would invent values in between)."""
    fig = px.line(df, x=x, y=y, color=color, title=title, markers=True,
                  color_discrete_map=color_map or {})
    fig.update_traces(line=dict(width=2, shape="linear"),
                      marker=dict(size=8, line=dict(width=2, color=theme.RING)),
                      hovertemplate=f"%{{x}}<br><b>%{{y:{y_fmt}}}</b><extra>%{{fullData.name}}</extra>")
    if color is None:
        fig.update_traces(line_color=theme.SERIES[0], marker_color=theme.SERIES[0])
    if _is_year(df[x]):
        year_axis(fig, df[x])
    fig.update_xaxes(title=None)
    fig.update_yaxes(title=y_title)
    return style_fig(fig, height, hover="x unified" if color else "closest",
                     legend=color is not None)


def scatter(df: pd.DataFrame, x: str, y: str, size: str, hover_name: str, title: str = "",
            height: int = 440, x_title: str = "", y_title: str = "", text: Optional[str] = None):
    fig = px.scatter(df, x=x, y=y, size=size, hover_name=hover_name, title=title, text=text,
                     size_max=34)
    fig.update_traces(marker=dict(color=theme.SERIES[0], opacity=0.55,
                                  line=dict(width=1.5, color=theme.RING)),
                      textfont=dict(color=theme.INK, size=11))
    fig.update_xaxes(title=x_title, showgrid=True, gridcolor=theme.GRID)
    fig.update_yaxes(title=y_title)
    return style_fig(fig, height, legend=False)


def table(df: pd.DataFrame, columns: dict, height: Optional[int] = None,
          download: Optional[str] = None) -> None:
    """Show selected columns with friendly headers. ``download`` (a file name
    without extension) adds a CSV download of exactly the columns shown."""
    cols = [c for c in columns if c in df.columns]
    shown = df[cols].rename(columns=columns)
    kwargs = {"height": height} if height else {}
    st.dataframe(shown, hide_index=True, width="stretch", placeholder="-", **kwargs)
    if download:
        st.download_button("Download CSV", data=to_csv(shown), file_name=f"{download}.csv",
                           mime="text/csv", key=f"dl_{download}", on_click="ignore")


def to_csv(df: pd.DataFrame) -> bytes:
    """UTF-8 CSV with a byte-order mark, so Excel reads names with accents correctly."""
    return df.to_csv(index=False).encode("utf-8-sig")


def file_slug(*parts) -> str:
    """Safe file name from labels, e.g. ('V Kohli', 'innings') -> 'v-kohli_innings'."""
    clean = ["".join(ch if ch.isalnum() else "-" for ch in str(p).lower()).strip("-")
             for p in parts if p not in (None, "")]
    return "_".join("-".join(filter(None, c.split("-"))) for c in clean)


def _hex_rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def scale_color(stops: list, t: float) -> str:
    """Colour at position ``t`` (0-1) of a list of (position, hex) stops."""
    t = min(1.0, max(0.0, t))
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if t <= p1:
            k = 0 if p1 == p0 else (t - p0) / (p1 - p0)
            a, b = _hex_rgb(c0), _hex_rgb(c1)
            return "#" + "".join(f"{round(x + (y - x) * k):02X}" for x, y in zip(a, b))
    return stops[-1][1]


def _luminance(h: str) -> float:
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in _hex_rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def label_color(fill: str) -> str:
    """Ink or canvas text, whichever contrasts more with the cell fill."""
    lum = _luminance(fill)
    on_ink = (_luminance(theme.INK) + 0.05) / (lum + 0.05)
    on_canvas = (lum + 0.05) / (_luminance(theme.CANVAS) + 0.05)
    return theme.INK if on_ink >= on_canvas else theme.CANVAS


def heatmap(z: pd.DataFrame, text: pd.DataFrame, hover: pd.DataFrame, title: str = "",
            stops: Optional[list] = None, zmin: Optional[float] = None,
            zmax: Optional[float] = None, height: Optional[int] = None):
    """Cell grid. ``z`` holds the colour values (NaN = no cell, e.g. too few balls),
    ``text`` the label printed in each cell and ``hover`` the tooltip. Each label is
    drawn in ink or canvas colour, whichever reads better on its fill."""
    stops = stops or theme.SEQUENTIAL
    vals = z.to_numpy(dtype=float)
    lo = np.nanmin(vals) if zmin is None and np.isfinite(vals).any() else (zmin or 0)
    hi = np.nanmax(vals) if zmax is None and np.isfinite(vals).any() else (zmax or 1)
    span = (hi - lo) or 1
    xs, ys = [str(c) for c in z.columns], [str(r) for r in z.index]
    fig = go.Figure(go.Heatmap(
        z=vals, x=xs, y=ys, zmin=lo, zmax=hi, xgap=2, ygap=2, showscale=False,
        colorscale=[[p, c] for p, c in stops], text=hover.to_numpy(),
        hovertemplate="%{text}<extra></extra>"))
    for i in range(len(ys)):
        for j in range(len(xs)):
            v = vals[i, j]
            if np.isfinite(v):
                # by index: a label such as "2008" would be read as position 2008
                fig.add_annotation(x=j, y=i, text=str(text.iat[i, j]), showarrow=False,
                                   font=dict(size=12, color=label_color(
                                       scale_color(stops, (v - lo) / span))))
    fig.update_xaxes(type="category", title=None, side="top", showgrid=False)
    fig.update_yaxes(type="category", title=None, autorange="reversed", showgrid=False)
    fig.update_layout(title=title, plot_bgcolor="rgba(0,0,0,0)")
    style_fig(fig, height or 90 + 36 * len(ys), legend=False)
    fig.update_layout(margin=dict(l=8, r=16, t=84, b=8))   # room for the top axis
    return fig


REDUCED_MOTION_COOKIE = "rm"   # "0" = motion is fine, "1" = reduce; set by app.py
_PROBE = ("<script>try{document.cookie='" + REDUCED_MOTION_COOKIE + "='+"
          "(matchMedia('(prefers-reduced-motion: reduce)').matches?1:0)+"
          "';path=/;max-age=31536000;SameSite=Lax'}catch(e){}</script>")


def motion_ok() -> bool:
    """True only when the browser has said it does not ask for reduced motion.
    Unknown (first visit, cookies blocked) counts as reduced: a visitor who asked
    for less motion is never animated by mistake."""
    try:
        return st.context.cookies.get(REDUCED_MOTION_COOKIE) == "0"
    except Exception:
        return False


def probe_reduced_motion() -> None:
    """Record the browser's prefers-reduced-motion in a cookie (read on the next
    page load by ``motion_ok``). Runs once per session."""
    if not st.session_state.get("_rm_probed"):
        st.session_state["_rm_probed"] = True
        st.html(_PROBE, unsafe_allow_javascript=True)


def chart(fig, key: Optional[str] = None) -> None:
    """Render a Plotly figure. A stable ``key`` lets Plotly tween between states
    (e.g. when the player changes) instead of redrawing from scratch; the tween is
    off for visitors who ask for reduced motion."""
    fig.update_layout(transition=dict(duration=280 if motion_ok() else 0, easing="cubic-out"))
    st.plotly_chart(fig, width="stretch", config=theme.PLOTLY_CONFIG, key=key)


def hchart(fig, key: str) -> None:
    """Horizontal bar chart in its own keyed container (stable identity across reruns)."""
    with st.container(key=f"hbar_{key}"):
        chart(fig, key=key)


PHASE_ORDER = ["powerplay", "middle", "death"]
PHASE_LABELS = {"powerplay": "Powerplay 1\u20136", "middle": "Middle 7\u201315",
                "death": "Death 16\u201320"}


def phase_axis(fig, axis: str = "x") -> None:
    """Show each phase with its overs ("Powerplay 1-6"), in innings order. The
    data keeps its plain phase names; only the tick text changes."""
    kw = dict(categoryorder="array", categoryarray=PHASE_ORDER, tickvals=PHASE_ORDER,
              ticktext=[PHASE_LABELS[p] for p in PHASE_ORDER])
    (fig.update_xaxes if axis == "x" else fig.update_yaxes)(**kw)


def show_identity(player_id: int) -> None:
    """The selected player as the page's focus: name, span, matches per
    competition and latest team (over the whole database, not the filters)."""
    who = run("player_identity", player_id)
    span = f"{(who['first_match'] or '')[:4]}\u2013{(who['last_match'] or '')[:4]}"
    comps = " \u00b7 ".join(f"{COMPETITION_LABELS.get(c, c)} {n}"
                            for c, n in who["competitions"].items())
    meta = [span, f"{who['matches']} matches: {comps}"]
    if who["last_team"]:
        meta.append(who["last_team"])
    theme.identity(who["name"], "  \u00b7  ".join(meta))


def empty_note(what: str = "data") -> None:
    theme.state("empty", f"No {what} for the selected filters.")
