"""Visual system: palette tokens, Plotly template, page CSS and layout components.

Data colours come from a palette validated for colour-vision deficiency against
the chart surface (#12151C): the first three categorical slots pass the strict
all-pairs check, so competitions and compared players are always safe to tell
apart. Gold is the interface accent only and never encodes data.
"""

from __future__ import annotations

import html

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# ---------------------------------------------------------------------------
# tokens
# ---------------------------------------------------------------------------
PAGE = "#0B0D12"
SURFACE = "#12151C"
SURFACE_2 = "#161A22"
BORDER = "rgba(255,255,255,0.07)"
INK = "#ECEEF2"
INK_2 = "#9BA3AF"
INK_3 = "#6B7280"
GRID = "#21252E"
BASELINE = "#3A3F4A"
GOLD = "#D4AF6A"
MUTED_MARK = "#3A4150"          # de-emphasised bars in highlight charts

SERIES = ["#338CED", "#E76624", "#00A888", "#D28E05", "#E24D8B", "#9887EF"]
COMPETITION = {"IPL": SERIES[0], "SMAT": SERIES[1], "T20I": SERIES[2], "All": "#8A93A3"}
PLAYER_A, PLAYER_B = SERIES[0], SERIES[1]
# phases are ordered -> one-hue ordinal ramp (validated with --ordinal)
PHASE = {"powerplay": "#9DC8F7", "middle": "#338CED", "death": "#1B64BE"}

FONT = "Inter, ui-sans-serif, system-ui, -apple-system, 'Segoe UI', sans-serif"

# ---------------------------------------------------------------------------
# Plotly template
# ---------------------------------------------------------------------------
_template = go.layout.Template()
_template.layout = go.Layout(
    font=dict(family=FONT, size=13, color=INK_2),
    title=dict(font=dict(family=FONT, size=15, color=INK), x=0, xanchor="left",
               y=0.97, yanchor="top", pad=dict(l=2)),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    colorway=SERIES,
    margin=dict(l=8, r=8, t=56, b=8),
    xaxis=dict(showgrid=False, linecolor=BASELINE, ticks="", zeroline=False,
               tickfont=dict(color=INK_2), title=dict(font=dict(color=INK_3, size=12))),
    yaxis=dict(gridcolor=GRID, gridwidth=1, zeroline=False, linecolor="rgba(0,0,0,0)",
               tickfont=dict(color=INK_2), title=dict(font=dict(color=INK_3, size=12))),
    legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, xanchor="left",
                font=dict(color=INK_2, size=12), title=None, bgcolor="rgba(0,0,0,0)"),
    hoverlabel=dict(bgcolor=SURFACE_2, bordercolor="#2C3240",
                    font=dict(family=FONT, color=INK, size=13)),
    bargap=0.38,
    bargroupgap=0.12,
    # animate between states when a filter or player changes
    transition=dict(duration=550, easing="cubic-in-out"),
)
pio.templates["cricket"] = _template
pio.templates.default = "cricket"

PLOTLY_CONFIG = {"displayModeBar": False, "scrollZoom": False}


# ---------------------------------------------------------------------------
# page CSS
# ---------------------------------------------------------------------------
_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"], .stApp, .stMarkdown, button, input, textarea, select {{
  font-family: {FONT} !important;
  font-feature-settings: "tnum" 1, "cv11" 1;
}}
.stApp {{
  background:
    radial-gradient(1200px 600px at 50% -200px, rgba(51,140,237,0.08), transparent 70%),
    {PAGE};
}}
.block-container {{ padding-top: 2.2rem; padding-bottom: 4rem; max-width: 1320px; }}
header[data-testid="stHeader"] {{ background: transparent; }}

/* ---------- typography ---------- */
h1, h2, h3, h4 {{ letter-spacing: -0.02em; color: {INK}; }}
h1 {{ font-weight: 750 !important; }}
.stMarkdown p, .stCaption, [data-testid="stCaptionContainer"] {{ color: {INK_2}; }}
[data-testid="stCaptionContainer"] p {{ font-size: 0.84rem; line-height: 1.55; }}

/* ---------- page header ---------- */
.pg-head {{ margin: 0.2rem 0 1.6rem; animation: rise .6s cubic-bezier(.2,.7,.2,1) both; }}
.pg-eyebrow {{ font-size: .74rem; font-weight: 600; letter-spacing: .16em; text-transform: uppercase;
              color: {GOLD}; margin-bottom: .55rem; }}
.pg-title {{ font-size: 2.4rem; font-weight: 760; letter-spacing: -0.03em; color: {INK};
            line-height: 1.08; margin: 0; }}
.pg-sub {{ color: {INK_2}; font-size: 1.02rem; margin-top: .6rem; max-width: 760px; line-height: 1.6; }}

/* ---------- hero ---------- */
.hero {{ text-align: center; padding: 4.2rem 1rem 3rem; position: relative; }}
.hero .pg-eyebrow {{ animation: rise .7s cubic-bezier(.2,.7,.2,1) both; }}
.hero h1.hero-title {{
  font-size: clamp(2.8rem, 6.2vw, 5.4rem); font-weight: 800; line-height: 1.02;
  letter-spacing: -0.045em; margin: 0 auto; max-width: 1050px;
  background: linear-gradient(180deg, #FFFFFF 0%, #C9CED8 100%);
  -webkit-background-clip: text; background-clip: text; color: transparent;
  animation: rise .8s .05s cubic-bezier(.2,.7,.2,1) both;
}}
.hero .hero-sub {{ color: {INK_2}; font-size: clamp(1rem, 1.5vw, 1.2rem); max-width: 720px;
                   margin: 1.4rem auto 0; line-height: 1.65;
                   animation: rise .8s .15s cubic-bezier(.2,.7,.2,1) both; }}
.hero-rule {{ width: 64px; height: 2px; background: {GOLD}; margin: 2.2rem auto 0; border-radius: 2px;
              animation: grow-x .9s .35s cubic-bezier(.2,.7,.2,1) both; transform-origin: center; }}

/* ---------- stat tiles ---------- */
.tiles {{ display: grid; gap: 14px; margin: .4rem 0 1.4rem;
          grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); }}
.tile {{ background: linear-gradient(180deg, {SURFACE_2}, {SURFACE}); border: 1px solid {BORDER};
         border-radius: 14px; padding: 18px 20px 16px; position: relative; overflow: hidden;
         transition: transform .25s cubic-bezier(.2,.7,.2,1), border-color .25s, box-shadow .25s;
         animation: rise .6s cubic-bezier(.2,.7,.2,1) both; }}
.tile:hover {{ transform: translateY(-3px); border-color: rgba(212,175,106,0.35);
               box-shadow: 0 14px 34px -18px rgba(0,0,0,.8); }}
.tile .lbl {{ font-size: .72rem; font-weight: 600; letter-spacing: .12em; text-transform: uppercase;
              color: {INK_3}; }}
.tile .val {{ font-size: 1.85rem; font-weight: 700; color: {INK}; letter-spacing: -0.02em;
              margin-top: .35rem; line-height: 1.1; }}
.tile .note {{ font-size: .78rem; color: {INK_2}; margin-top: .3rem; }}
.tiles .tile:nth-child(2) {{ animation-delay: .05s; }} .tiles .tile:nth-child(3) {{ animation-delay: .1s; }}
.tiles .tile:nth-child(4) {{ animation-delay: .15s; }} .tiles .tile:nth-child(5) {{ animation-delay: .2s; }}
.tiles .tile:nth-child(6) {{ animation-delay: .25s; }}
.tiles.hero-tiles .val {{ font-size: 2.3rem; }}

/* ---------- section header ---------- */
.sec {{ display: flex; align-items: baseline; gap: 14px; margin: 2.2rem 0 .8rem;
        padding-bottom: .55rem; border-bottom: 1px solid {BORDER}; }}
.sec h3 {{ font-size: 1.12rem; font-weight: 650; margin: 0; color: {INK}; letter-spacing: -0.01em; }}
.sec span {{ color: {INK_3}; font-size: .84rem; }}

/* ---------- callout ---------- */
.callout {{ border: 1px solid {BORDER}; border-left: 2px solid {GOLD}; background: {SURFACE};
            border-radius: 10px; padding: 14px 18px; color: {INK}; margin: .4rem 0 1rem;
            animation: rise .5s cubic-bezier(.2,.7,.2,1) both; }}
.callout b {{ color: #FFFFFF; }}

/* ---------- native widgets ---------- */
[data-testid="stMetric"] {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px;
                            padding: 14px 16px; transition: transform .25s, border-color .25s; }}
[data-testid="stMetric"]:hover {{ transform: translateY(-2px); border-color: rgba(212,175,106,0.35); }}
[data-testid="stMetricLabel"] p {{ font-size: .72rem !important; letter-spacing: .1em;
                                   text-transform: uppercase; color: {INK_3} !important; }}
[data-testid="stDataFrame"] {{ border-radius: 12px; overflow: hidden; border: 1px solid {BORDER};
                               animation: fade .6s ease both; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 6px; border-bottom: 1px solid {BORDER}; }}
.stTabs [data-baseweb="tab"] {{ height: 42px; padding: 0 16px; color: {INK_2};
                                transition: color .2s; }}
.stTabs [data-baseweb="tab"]:hover {{ color: {INK}; }}
.stTabs [aria-selected="true"] {{ color: {INK} !important; }}
.stTabs [data-baseweb="tab-highlight"] {{ background: {GOLD}; height: 2px; }}
[data-testid="stExpander"] details {{ border: 1px solid {BORDER}; border-radius: 12px; background: {SURFACE}; }}
[data-baseweb="select"] > div, [data-baseweb="input"] > div {{ transition: border-color .2s; }}
[data-baseweb="select"] > div:hover, [data-baseweb="input"] > div:hover {{ border-color: #3A4150; }}

/* ---------- sidebar ---------- */
[data-testid="stSidebar"] {{ border-right: 1px solid {BORDER}; }}
[data-testid="stSidebarNav"] a {{ border-radius: 8px; transition: background .2s, color .2s; }}
[data-testid="stSidebarNav"] a:hover {{ background: rgba(255,255,255,0.04); }}
[data-testid="stSidebarNav"] a[aria-current="page"] {{ background: rgba(212,175,106,0.10); }}
[data-testid="stSidebarNav"] a[aria-current="page"] span {{ color: {GOLD} !important; }}
.side-brand {{ font-weight: 750; letter-spacing: -0.02em; font-size: 1.05rem; color: {INK};
               margin: .2rem 0 .1rem; }}
.side-brand small {{ display: block; font-weight: 500; letter-spacing: .12em; font-size: .66rem;
                     text-transform: uppercase; color: {INK_3}; margin-top: .25rem; }}

/* ---------- charts: container ---------- */
[data-testid="stPlotlyChart"] {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 14px;
                                 padding: 6px 10px 2px; transition: border-color .3s, box-shadow .3s;
                                 animation: fade .5s ease both; }}
[data-testid="stPlotlyChart"]:hover {{ border-color: rgba(255,255,255,0.13);
                                       box-shadow: 0 18px 40px -24px rgba(0,0,0,.9); }}

/* ---------- charts: entrance animations on the SVG marks ---------- */
.js-plotly-plot .barlayer .point path {{
  transform-box: fill-box; transform-origin: 50% 100%;
  animation: bar-grow .8s cubic-bezier(.2,.75,.15,1) both;
}}
.js-plotly-plot .barlayer .trace:nth-child(2) .point path {{ animation-delay: .08s; }}
.js-plotly-plot .barlayer .trace:nth-child(3) .point path {{ animation-delay: .16s; }}
.js-plotly-plot .barlayer .bars .point:nth-child(2) path {{ animation-delay: .04s; }}
.js-plotly-plot .barlayer .bars .point:nth-child(3) path {{ animation-delay: .08s; }}
.js-plotly-plot .barlayer .bars .point:nth-child(4) path {{ animation-delay: .12s; }}
.js-plotly-plot .barlayer .bars .point:nth-child(5) path {{ animation-delay: .16s; }}
.js-plotly-plot .barlayer .bars .point:nth-child(n+6) path {{ animation-delay: .2s; }}
.js-plotly-plot .barlayer .point path:hover {{ filter: brightness(1.18); }}
.js-plotly-plot .barlayer .point path {{ transition: filter .18s ease; }}
/* horizontal bars (charts wrapped in st.container(key="hbar...")) grow from the left */
[class*="st-key-hbar"] .js-plotly-plot .barlayer .point path {{ transform-origin: 0% 50%;
                                                               animation-name: bar-grow-x; }}

.js-plotly-plot .pielayer .slice path.surface {{
  transform-box: view-box; animation: slice-in .9s cubic-bezier(.2,.75,.15,1) both;
  transition: filter .18s ease;
}}
.js-plotly-plot .pielayer .slice:hover path.surface {{ filter: brightness(1.2); }}
.js-plotly-plot .pielayer .slice:nth-child(2) path.surface {{ animation-delay: .06s; }}
.js-plotly-plot .pielayer .slice:nth-child(3) path.surface {{ animation-delay: .12s; }}
.js-plotly-plot .pielayer .slice:nth-child(4) path.surface {{ animation-delay: .18s; }}
.js-plotly-plot .pielayer .slice:nth-child(n+5) path.surface {{ animation-delay: .24s; }}

.js-plotly-plot .scatterlayer .js-line {{
  stroke-dasharray: 2600; stroke-dashoffset: 2600;
  animation: draw 1.4s cubic-bezier(.4,.1,.2,1) forwards;
}}
.js-plotly-plot .scatterlayer .points path {{ animation: pop .5s .55s cubic-bezier(.2,.75,.15,1) both;
                                              transform-box: fill-box; transform-origin: center; }}
.js-plotly-plot .scatterlayer .points path:hover {{ filter: brightness(1.25); }}

/* ---------- headline number ---------- */
.bignum {{ text-align: center; padding: 2.2rem 1rem 1.6rem; background:
           radial-gradient(500px 220px at 50% 0%, rgba(212,175,106,0.10), transparent 70%), {SURFACE};
           border: 1px solid {BORDER}; border-radius: 18px; margin: .4rem 0 1.2rem;
           animation: rise .7s cubic-bezier(.2,.7,.2,1) both; }}
.bignum .lbl {{ font-size: .74rem; letter-spacing: .18em; text-transform: uppercase; color: {GOLD};
                font-weight: 600; }}
.bignum .num {{ font-size: clamp(4.5rem, 10vw, 7.5rem); font-weight: 800; letter-spacing: -0.05em;
                line-height: 1; margin: .7rem 0 .5rem; color: #FFFFFF;
                animation: rise .9s .1s cubic-bezier(.2,.7,.2,1) both; }}
.bignum .sub {{ color: {INK_2}; font-size: 1rem; max-width: 640px; margin: 0 auto; line-height: 1.6; }}
.bignum .sub b {{ color: {INK}; }}

/* ---------- versus card ---------- */
.vs {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 16px; padding: 22px 26px 12px;
       animation: rise .6s cubic-bezier(.2,.7,.2,1) both; }}
.vs-head {{ display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; margin-bottom: 14px; }}
.vs-name {{ font-size: 1.45rem; font-weight: 750; letter-spacing: -0.02em; color: {INK}; }}
.vs-name.b {{ text-align: right; }}
.vs-name i {{ display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin: 0 10px 2px 0; }}
.vs-name.b i {{ margin: 0 0 2px 10px; }}
.vs-mid {{ font-size: .72rem; letter-spacing: .2em; color: {INK_3}; font-weight: 600; padding: 0 18px; }}
.vs-row {{ display: grid; grid-template-columns: 1fr 150px 1fr; align-items: center; gap: 14px;
           padding: 9px 0; border-top: 1px solid {BORDER}; transition: background .2s; }}
.vs-row:hover {{ background: rgba(255,255,255,0.02); }}
.vs-lbl {{ text-align: center; font-size: .74rem; letter-spacing: .1em; text-transform: uppercase; color: {INK_3}; }}
.vs-side {{ display: flex; align-items: center; gap: 10px; }}
.vs-side.a {{ flex-direction: row-reverse; }}
.vs-val {{ min-width: 64px; font-weight: 650; font-size: 1.02rem; color: {INK_2}; }}
.vs-side.a .vs-val {{ text-align: right; }}
.vs-val.win {{ color: #FFFFFF; }}
.vs-track {{ flex: 1; height: 6px; background: rgba(255,255,255,0.04); border-radius: 6px; overflow: hidden;
             display: flex; }}
.vs-side.a .vs-track {{ justify-content: flex-end; }}
.vs-fill {{ height: 100%; border-radius: 6px; opacity: .35;
            animation: grow-x .9s cubic-bezier(.2,.75,.15,1) both; }}
.vs-side.a .vs-fill {{ transform-origin: right; }} .vs-side.b .vs-fill {{ transform-origin: left; }}
.vs-fill.win {{ opacity: 1; }}

@keyframes rise   {{ from {{ opacity: 0; transform: translateY(14px); }} to {{ opacity: 1; transform: none; }} }}
@keyframes fade   {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
@keyframes grow-x {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}
@keyframes bar-grow   {{ from {{ transform: scaleY(0); }} to {{ transform: scaleY(1); }} }}
@keyframes bar-grow-x {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}
@keyframes slice-in {{ from {{ opacity: 0; transform: scale(.86) rotate(-8deg); }}
                      to   {{ opacity: 1; transform: none; }} }}
@keyframes draw   {{ to {{ stroke-dashoffset: 0; }} }}
@keyframes pop    {{ from {{ opacity: 0; transform: scale(.2); }} to {{ opacity: 1; transform: none; }} }}

@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ animation: none !important; transition: none !important; }}
  .js-plotly-plot .scatterlayer .js-line {{ stroke-dasharray: none; stroke-dashoffset: 0; }}
}}
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# components
# ---------------------------------------------------------------------------

def _e(text) -> str:
    return html.escape(str(text))


def page_header(title: str, subtitle: str = "", eyebrow: str = "") -> None:
    st.markdown(
        f'<div class="pg-head">'
        f'{f"<div class=pg-eyebrow>{_e(eyebrow)}</div>" if eyebrow else ""}'
        f'<h1 class="pg-title">{_e(title)}</h1>'
        f'{f"<div class=pg-sub>{_e(subtitle)}</div>" if subtitle else ""}'
        f"</div>", unsafe_allow_html=True)


def hero(title: str, subtitle: str, eyebrow: str = "") -> None:
    st.markdown(
        f'<section class="hero">'
        f'{f"<div class=pg-eyebrow>{_e(eyebrow)}</div>" if eyebrow else ""}'
        f'<h1 class="hero-title">{_e(title)}</h1>'
        f'<p class="hero-sub">{_e(subtitle)}</p>'
        f'<div class="hero-rule"></div></section>', unsafe_allow_html=True)


def tiles(items: list[tuple], hero_size: bool = False) -> None:
    """Stat tiles: items are (label, value) or (label, value, note)."""
    cells = []
    for item in items:
        label, value = item[0], item[1]
        note = f'<div class="note">{_e(item[2])}</div>' if len(item) > 2 and item[2] else ""
        cells.append(f'<div class="tile"><div class="lbl">{_e(label)}</div>'
                     f'<div class="val">{_e(value)}</div>{note}</div>')
    cls = "tiles hero-tiles" if hero_size else "tiles"
    st.markdown(f'<div class="{cls}">{"".join(cells)}</div>', unsafe_allow_html=True)


def section(title: str, note: str = "") -> None:
    st.markdown(f'<div class="sec"><h3>{_e(title)}</h3>'
                f'{f"<span>{_e(note)}</span>" if note else ""}</div>', unsafe_allow_html=True)


def big_number(label: str, value: str, sub_html: str = "") -> None:
    """Headline number: one big centred value. ``sub_html`` may contain <b> tags."""
    st.markdown(f'<div class="bignum"><div class="lbl">{_e(label)}</div>'
                f'<div class="num">{_e(value)}</div><div class="sub">{sub_html}</div></div>',
                unsafe_allow_html=True)


def callout(text_html: str) -> None:
    """A highlighted one-line finding. ``text_html`` may contain <b> tags only."""
    st.markdown(f'<div class="callout">{text_html}</div>', unsafe_allow_html=True)


def versus(name_a: str, name_b: str, rows: list[dict]) -> None:
    """Side-by-side comparison card.

    rows: dicts with label, a, b (numbers or None), fmt (format spec) and
    lower_better (bool). Bars are scaled per row; the better value is lit.
    """
    body = []
    for i, r in enumerate(rows):
        a, b = r.get("a"), r.get("b")
        spec = r.get("fmt", ",.2f")
        def show(v):
            return "-" if v is None or v != v else format(v, spec)
        win = ""
        if a is not None and b is not None and a == a and b == b and a != b and not r.get("neutral"):
            win = "a" if (a < b) == bool(r.get("lower_better")) else "b"
        top = max([v for v in (a, b) if v is not None and v == v] or [1]) or 1
        wa = 0 if a is None or a != a else max(4, 100 * a / top)
        wb = 0 if b is None or b != b else max(4, 100 * b / top)
        delay = f"animation-delay:{0.05 * i:.2f}s"
        body.append(
            f'<div class="vs-row">'
            f'<div class="vs-side a"><span class="vs-val {"win" if win == "a" else ""}">{_e(show(a))}</span>'
            f'<div class="vs-track"><div class="vs-fill {"win" if win == "a" else ""}" '
            f'style="width:{wa:.0f}%;background:{PLAYER_A};{delay}"></div></div></div>'
            f'<div class="vs-lbl">{_e(r["label"])}</div>'
            f'<div class="vs-side b"><div class="vs-track"><div class="vs-fill {"win" if win == "b" else ""}" '
            f'style="width:{wb:.0f}%;background:{PLAYER_B};{delay}"></div></div>'
            f'<span class="vs-val {"win" if win == "b" else ""}">{_e(show(b))}</span></div>'
            f"</div>")
    st.markdown(
        f'<div class="vs"><div class="vs-head">'
        f'<div class="vs-name a"><i style="background:{PLAYER_A}"></i>{_e(name_a)}</div>'
        f'<div class="vs-mid">VS</div>'
        f'<div class="vs-name b">{_e(name_b)}<i style="background:{PLAYER_B}"></i></div>'
        f'</div>{"".join(body)}</div>', unsafe_allow_html=True)


def sidebar_brand() -> None:
    st.sidebar.markdown('<div class="side-brand">Cricket Analytics'
                        '<small>IPL · SMAT · India T20I</small></div>', unsafe_allow_html=True)
