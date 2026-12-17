"""Design system: tokens, Plotly template, the one CSS block and the components.

Direction: broadcast graphics over a quiet data terminal. Neutral, flat
grounds; structure from rules and spacing rather than boxes; a condensed face
for headline figures and names, a mono face for numbers in rows; one muted
green accent for the interface (never for data).

Rules every page follows (enforced here, so pages never write their own CSS):
- Text colours: INK for reading, INK_2 for secondary text, INK_3 for labels
  only. All three pass WCAG AA on every ground (tests/test_theme.py).
- Spacing comes from SPACE (4 px steps); radii from RADIUS ("sharp" scale).
- Labels are sentence case, 13 px, weight 500: no tracked capitals.
- No entrance animations: a dashboard is rerun constantly, and content that
  animates in on every rerun reads as lag. Plotly tweens data changes (under
  300 ms); nothing else moves.
- Data colours come from SERIES, validated for colour-vision deficiency
  against SURFACE. The accent never encodes data.
"""

from __future__ import annotations

import html
from typing import Optional

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# ---------------------------------------------------------------------------
# tokens (keep .streamlit/config.toml in step)
# ---------------------------------------------------------------------------
CANVAS = "#08090B"
SURFACE = "#18191D"
RAISED = "#232428"
SIDEBAR = "#0E0F12"
BORDER = "#2C2D32"
HAIRLINE = "#1E1F23"
INK = "#F5F5F7"          # 14.2:1 on RAISED (worst ground)
INK_2 = "#B4B4BA"        # 7.5:1
INK_3 = "#8E8E95"        # 4.8:1 - labels only
ACCENT = "#30D158"       # the one bright accent (Apple Sports-inspired)
GRID = HAIRLINE
BASELINE = "#3A3B41"
MUTED_MARK = "#3A3B41"   # de-emphasised marks in highlight charts
RING = CANVAS            # ring around markers: the ground charts sit on

# validated: lightness band, chroma, CVD separation, contrast >= 3:1 on SURFACE
SERIES = ["#338CED", "#E76624", "#00A888", "#D28E05", "#E24D8B", "#9887EF"]
COMPETITION = {"IPL": SERIES[0], "SMAT": SERIES[1], "T20I": SERIES[2], "All": "#8A93A3"}
PLAYER_A, PLAYER_B = SERIES[0], SERIES[1]
# phases are ordered -> one-hue ordinal ramp
PHASE = {"powerplay": "#9DC8F7", "middle": "#338CED", "death": "#1B64BE"}
# heatmaps: magnitude -> one hue, dark (low) to light (high);
# polarity -> two poles around a neutral close to the surface
SEQUENTIAL = [(0.0, "#16263A"), (0.5, "#2F6FB8"), (1.0, "#9DC8F7")]
DIVERGING = [(0.0, "#338CED"), (0.5, "#2A323D"), (1.0, "#E76624")]

# status colours are reserved for states; they always come with a text label
STATUS = {"warning": "#D9A441", "error": "#E5675A", "info": INK_3}

SPACE = {1: 4, 2: 8, 3: 12, 4: 16, 5: 24, 6: 32, 7: 48, 8: 64}
RADIUS = {"sm": 4, "md": 6, "lg": 8}

FONT = "Inter, ui-sans-serif, system-ui, -apple-system, 'Segoe UI', sans-serif"
FONT_DISPLAY = "Inter, ui-sans-serif, system-ui, -apple-system, 'Segoe UI', sans-serif"
FONT_MONO = "'JetBrains Mono', ui-monospace, 'Cascadia Mono', Consolas, monospace"

# a forecast's range is shown only when it has been calibrated (see intervals.py)
DIFF_THRESHOLD = 0.02    # scorecard: differences under 2% are not called a lead

# ---------------------------------------------------------------------------
# Plotly template
# ---------------------------------------------------------------------------
_template = go.layout.Template()
_template.layout = go.Layout(
    font=dict(family=FONT, size=13, color=INK_2),
    # title pinned to the top of the figure, in the top margin (see common.style_fig)
    title=dict(font=dict(family=FONT, size=15, color=INK), x=0, xanchor="left",
               xref="container", y=1, yref="container", yanchor="top", pad=dict(l=0, t=8)),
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
    hoverlabel=dict(bgcolor=RAISED, bordercolor=BORDER,
                    font=dict(family=FONT, color=INK, size=13)),
    bargap=0.38,
    bargroupgap=0.12,
    # tween data changes (filter or player switch); under 300 ms, ease-out
    transition=dict(duration=280, easing="cubic-out"),
)
pio.templates["cricket"] = _template
pio.templates.default = "cricket"

PLOTLY_CONFIG = {"displayModeBar": False, "scrollZoom": False}

# ---------------------------------------------------------------------------
# CSS: one block. Our own components use our own classes. The few Streamlit
# selectors are listed in "Streamlit hooks" and are the only ones allowed.
# ---------------------------------------------------------------------------
_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:opsz,wght@14..32,400..800&family=JetBrains+Mono:wght@400;500&display=swap');

/* ---------- Streamlit hooks (the only Streamlit selectors) ---------- */
/* 1. content width and equal side margins */
[data-testid="stMainBlockContainer"] {{ max-width: 1280px; padding-top: {SPACE[6]}px;
                                        padding-bottom: {SPACE[8]}px; }}
/* 2. Streamlit greys the page while a rerun is in flight; that flash reads as
      lag. The running indicator (top right) still shows that work is happening. */
[data-stale="true"] {{ opacity: 1 !important; transition: none !important; }}
/* 3. filter chips: Streamlit fills them with the accent and white text (about 2:1,
      below AA) and they became the loudest thing on every page. Neutral chips,
      ink text: the accent stays for the one thing that matters on a page. */
[data-testid="stMultiSelectTagsContainer"] [role="group"] > span {{
  background: {RAISED}; color: {INK}; border: 1px solid {BORDER}; border-radius: {RADIUS["sm"]}px; }}
/* 4. active page in the navigation: a 2px accent rule on the left edge, the
      product's one accent used as a position marker (aria-current is the
      accessible state Streamlit already sets) */
[data-testid="stSidebarNavLink"][aria-current="page"] {{ box-shadow: inset 2px 0 0 {ACCENT}; }}
/* 5. the one filled (primary) button: Streamlit writes white on the light accent
      (about 2:1); canvas-dark text on it reads at 10:1 */
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primary"] p {{ color: {CANVAS}; }}

/* Our headings are real h1/h2 elements; Streamlit's markdown styles h1/h2 by
   element, so our classes are doubled to win on specificity, not !important. */

/* ---------- page header ---------- */
.pg-head {{ margin: 0 0 {SPACE[6]}px; max-width: 760px; }}
.kicker {{ font-size: 13px; font-weight: 500; color: {INK_3}; margin: 0 0 {SPACE[2]}px; }}
.kicker::before {{ content: ""; display: inline-block; width: 12px; height: 2px; background: {ACCENT};
                  vertical-align: middle; margin: -2px {SPACE[2]}px 0 0; }}
.pg-title.pg-title {{ font-size: 40px; font-weight: 650; letter-spacing: -0.025em; line-height: 1.1;
            color: {INK}; margin: 0; padding: 0; }}
.pg-sub {{ color: {INK_2}; font-size: 16px; line-height: 1.6; margin: {SPACE[3]}px 0 0; }}
/* the analytical context (filters in force) under every title: a terminal-style
   readout, so the sidebar never has to be opened to know what is shown */
.ctx {{ font-family: {FONT_MONO}; font-size: 13px; color: {INK_3}; margin: {SPACE[3]}px 0 0;
        display: flex; flex-wrap: wrap; gap: {SPACE[1]}px {SPACE[3]}px; }}
.ctx b {{ color: {INK_2}; font-weight: 500; }}
.ctx span + span::before {{ content: "/"; color: {BORDER}; margin-right: {SPACE[3]}px; }}

/* ---------- masthead (Overview only): an editorial front page, not a landing hero ---------- */
.hero {{ padding: {SPACE[6]}px 0 {SPACE[5]}px; }}
.hero-title.hero-title {{ font-family: {FONT_DISPLAY}; font-weight: 600; text-transform: none;
               font-size: clamp(40px, 4.4vw, 60px); line-height: 1.02; letter-spacing: -0.005em;
               color: {INK}; margin: 0; padding: 0; max-width: 24ch; text-wrap: balance; }}
.hero-sub.hero-sub {{ color: {INK_2}; font-size: 17px; line-height: 1.6; max-width: 60ch;
             margin: {SPACE[4]}px 0 0; }}
/* ---------- page index (Overview): links with one line each, in two columns ---------- */
/* st.page_link pads its text by 8px; the description starts on the same line as that text */
.ix-desc {{ font-size: 14px; color: {INK_3}; line-height: 1.5; margin: -{SPACE[1]}px 0 {SPACE[4]}px;
            padding-left: {SPACE[2]}px; max-width: 60ch; }}

/* ---------- stat strip: one ruled row, no boxes ---------- */
.strip {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
          border-top: 1px solid {BORDER}; border-bottom: 1px solid {BORDER};
          margin: 0 0 {SPACE[6]}px; }}
.strip .cell {{ padding: {SPACE[4]}px {SPACE[5]}px {SPACE[4]}px 0; }}
.strip .cell + .cell {{ border-left: 1px solid {HAIRLINE}; padding-left: {SPACE[5]}px; }}
.strip .lbl {{ font-size: 13px; font-weight: 500; color: {INK_3}; }}
.strip, .vs, .fc, .bignum {{ font-variant-numeric: tabular-nums; }}
.strip .val {{ font-family: {FONT_DISPLAY}; font-weight: 600; font-size: clamp(24px, 2.5vw, 36px); line-height: 1.1;
               color: {INK}; margin-top: {SPACE[1]}px; letter-spacing: 0; white-space: nowrap; }}
.strip .note {{ font-size: 13px; color: {INK_3}; margin-top: 2px; }}
/* a figure never breaks across lines ("552,37 / 6"); it shrinks on narrow screens instead */
.strip.big .val {{ font-size: clamp(26px, 2.9vw, 44px); }}

/* ---------- section header ---------- */
.sec {{ display: flex; flex-wrap: wrap; align-items: baseline; column-gap: {SPACE[4]}px;
        row-gap: {SPACE[1]}px; margin: {SPACE[7]}px 0 {SPACE[4]}px; padding-top: {SPACE[3]}px;
        border-top: 1px solid {BORDER}; }}
.sec-title.sec-title {{ font-size: 20px; font-weight: 600; letter-spacing: -0.01em; color: {INK};
              margin: 0; padding: 0; line-height: 1.3; }}
.sec-note {{ font-size: 14px; color: {INK_3}; }}

/* ---------- note / callout ---------- */
.callout {{ background: {SURFACE}; border-left: 2px solid {ACCENT}; border-radius: 0 {RADIUS['md']}px {RADIUS['md']}px 0;
            padding: {SPACE[4]}px {SPACE[5]}px; color: {INK_2}; margin: {SPACE[2]}px 0 {SPACE[5]}px;
            line-height: 1.6; max-width: 900px; }}
.callout b {{ color: {INK}; font-weight: 600; }}

/* ---------- states: empty, warning, error, coverage ---------- */
.state {{ border: 1px solid {BORDER}; border-radius: {RADIUS['md']}px; padding: {SPACE[4]}px {SPACE[5]}px;
          color: {INK_2}; margin: {SPACE[2]}px 0 {SPACE[5]}px; line-height: 1.6; }}
.state .tag {{ display: inline-block; font-size: 13px; font-weight: 600; margin-right: {SPACE[2]}px; }}

/* ---------- headline figure ---------- */
.bignum {{ border-top: 1px solid {BORDER}; border-bottom: 1px solid {BORDER};
           padding: {SPACE[5]}px 0; margin: 0 0 {SPACE[6]}px; }}
.bignum .lbl {{ font-size: 13px; font-weight: 500; color: {INK_3}; }}
.bignum .num {{ font-family: {FONT_DISPLAY}; font-weight: 600; font-size: 40px; line-height: 1.05;
                color: {INK}; margin: {SPACE[1]}px 0 {SPACE[2]}px; }}
.bignum .sub {{ color: {INK_2}; font-size: 16px; max-width: 70ch; line-height: 1.6; }}
.bignum .sub b {{ color: {INK}; font-weight: 600; }}

/* ---------- player identity ---------- */
.ident {{ display: flex; align-items: baseline; gap: {SPACE[2]}px {SPACE[4]}px; flex-wrap: wrap;
          margin: {SPACE[4]}px 0 {SPACE[4]}px; }}
.ident .chip {{ width: 10px; height: 10px; border-radius: 2px; display: inline-block; flex: none;
                transform: translateY(-2px); }}
.ident .name {{ font-family: {FONT_DISPLAY}; font-weight: 600; font-size: 34px; line-height: 1.05;
                color: {INK}; white-space: nowrap; }}
.ident .meta {{ font-size: 14px; color: {INK_3}; }}

/* ---------- scorecard (two players) ---------- */
.vs {{ border-top: 1px solid {BORDER}; border-bottom: 1px solid {BORDER}; margin: 0 0 {SPACE[3]}px; }}
.vs-head {{ display: grid; grid-template-columns: 1fr auto 1fr; align-items: center;
            padding: {SPACE[4]}px 0; }}
.vs-name {{ font-family: {FONT_DISPLAY}; font-weight: 600; font-size: 26px; line-height: 1.1; color: {INK};
            display: flex; align-items: center; gap: {SPACE[2]}px; min-width: 0; }}
.vs-name span {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
.vs-name.b {{ justify-content: flex-end; }}
.vs-name i {{ width: 10px; height: 10px; border-radius: 2px; flex: none; }}
.vs-mid {{ font-size: 13px; color: {INK_3}; padding: 0 {SPACE[4]}px; }}
.vs-row {{ display: grid; grid-template-columns: 1fr minmax(120px, 190px) 1fr; align-items: center;
           column-gap: {SPACE[4]}px; padding: {SPACE[2]}px 0; border-top: 1px solid {HAIRLINE}; }}
.vs-lbl {{ text-align: center; font-size: 13px; font-weight: 500; color: {INK_3}; line-height: 1.3; }}
.vs-side {{ display: flex; align-items: center; gap: {SPACE[3]}px; min-width: 0; }}
.vs-side.a {{ flex-direction: row-reverse; }}
.vs-val {{ font-family: {FONT_MONO}; font-size: 15px; font-weight: 500; color: {INK_2};
           min-width: 72px; white-space: nowrap; }}
.vs-side.a .vs-val {{ text-align: right; }}
.vs-val.win {{ color: {INK}; }}
.vs-track {{ flex: 1; height: 4px; background: {HAIRLINE}; border-radius: 2px; overflow: hidden; display: flex; }}
.vs-side.a .vs-track {{ justify-content: flex-end; }}
.vs-fill {{ height: 100%; border-radius: 2px; opacity: .4; }}
.vs-fill.win {{ opacity: 1; }}

/* ---------- forecast with range ---------- */
.fc {{ padding: {SPACE[3]}px 0; border-top: 1px solid {HAIRLINE}; }}
.fc .lbl {{ font-size: 13px; font-weight: 500; color: {INK_3}; }}
.fc .row {{ display: flex; align-items: baseline; gap: {SPACE[3]}px; flex-wrap: wrap; }}
.fc .val {{ font-family: {FONT_MONO}; font-size: 20px; font-weight: 500; color: {INK}; }}
.fc .rng {{ font-size: 14px; color: {INK_2}; }}
.fc .bar {{ position: relative; height: 4px; background: {HAIRLINE}; border-radius: 2px; margin-top: {SPACE[2]}px;
            max-width: 360px; }}
.fc .bar .span {{ position: absolute; top: 0; height: 4px; border-radius: 2px; opacity: .45; }}
.fc .bar .tick {{ position: absolute; top: -4px; width: 2px; height: 12px; border-radius: 1px; }}

/* ---------- chart footnote: n, unit, caveat ---------- */
.chart-note {{ font-size: 13px; color: {INK_3}; margin: -{SPACE[2]}px 0 {SPACE[4]}px; line-height: 1.5; }}

/* ---------- keyboard focus: a clear ring on everything reached with Tab ---------- */
/* :focus-visible only, so mouse clicks stay quiet. Streamlit's own focus cue on
   links and toolbar buttons is a faint background, too weak to see. */
/* the pseudo-class is doubled to outrank Streamlit's "outline: none" without !important */
a:focus-visible:focus-visible, button:focus-visible:focus-visible,
[role="tab"]:focus-visible:focus-visible, summary:focus-visible:focus-visible,
[tabindex]:focus-visible:focus-visible {{ outline: 2px solid {ACCENT}; outline-offset: 2px; border-radius: {RADIUS["sm"]}px; }}

/* ---------- interaction feedback ---------- */
/* A pressed button scales to 0.97 for 100 ms (ease-out): the press is felt at once.
   Hover colour changes only where a real pointer can hover. Both are left out
   entirely when the visitor asks for reduced motion. */
@media (prefers-reduced-motion: no-preference) {{
  button {{ transition: transform 100ms cubic-bezier(.23, 1, .32, 1); }}
  button:active:not(:disabled) {{ transform: scale(.97); }}
}}
@media (hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference) {{
  a {{ transition: background-color 150ms ease, color 150ms ease; }}
}}

@media (max-width: 640px) {{
  .ident .name {{ font-size: 28px; white-space: normal; }}
  /* the top bar carries the logo on phones and sits over the page */
  [data-testid="stMainBlockContainer"] {{ padding-top: {SPACE[8]}px; }}
  .pg-title.pg-title {{ font-size: 30px; }}
  .strip .cell {{ padding-right: {SPACE[3]}px; }}
  .strip {{ grid-template-columns: 1fr 1fr; }}
  .strip .cell + .cell {{ padding-left: {SPACE[3]}px; }}
  .strip .cell:nth-child(odd) {{ border-left: 0; padding-left: 0; }}
  .strip .cell:nth-child(n+3) {{ border-top: 1px solid {HAIRLINE}; }}
  .strip .val {{ font-size: 28px; }}
  .vs-row {{ grid-template-columns: 1fr minmax(84px, 110px) 1fr; column-gap: {SPACE[2]}px; }}
  .vs-val {{ min-width: 0; font-size: 14px; }}
  .vs-name {{ font-size: 20px; }}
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


def context_html() -> str:
    """The filters in force, as set by app.py (``st.session_state["context"]``)."""
    parts = st.session_state.get("context") or []
    return ('<div class="ctx" aria-label="Filters in force">'
            + "".join(f"<span>{p}</span>" for p in parts) + "</div>") if parts else ""


def page_header(title: str, subtitle: str = "", eyebrow: str = "", context: bool = True) -> None:
    """Page title with an optional kicker (the page's section), a one-line purpose
    and the filters in force."""
    st.markdown(
        f'<div class="pg-head">'
        f'{f"<div class=kicker>{_e(eyebrow)}</div>" if eyebrow else ""}'
        f'<h1 class="pg-title">{_e(title)}</h1>'
        f'{f"<p class=pg-sub>{_e(subtitle)}</p>" if subtitle else ""}'
        f'{context_html() if context else ""}'
        f"</div>", unsafe_allow_html=True)


def hero(title: str, subtitle: str, eyebrow: str = "") -> None:
    """Overview masthead: left-aligned on the content edge, no effects, with the
    filters in force underneath."""
    st.markdown(
        f'<section class="hero">'
        f'{f"<div class=kicker>{_e(eyebrow)}</div>" if eyebrow else ""}'
        f'<h1 class="hero-title">{_e(title)}</h1>'
        f'<p class="hero-sub">{_e(subtitle)}</p>{context_html()}</section>', unsafe_allow_html=True)


def tiles(items: list[tuple], hero_size: bool = False) -> None:
    """Stat strip. Items are (label, value) or (label, value, note); use the note
    for the denominator or context ("of 2,738 players", "since 2016")."""
    cells = []
    for item in items:
        label, value = item[0], item[1]
        note = f'<div class="note">{_e(item[2])}</div>' if len(item) > 2 and item[2] else ""
        cells.append(f'<div class="cell"><div class="lbl">{_e(label)}</div>'
                     f'<div class="val">{_e(value)}</div>{note}</div>')
    cls = "strip big" if hero_size else "strip"
    st.markdown(f'<div class="{cls}">{"".join(cells)}</div>', unsafe_allow_html=True)


def section(title: str, note: str = "") -> None:
    st.markdown(f'<div class="sec"><h2 class="sec-title">{_e(title)}</h2>'
                f'{f"<span class=sec-note>{_e(note)}</span>" if note else ""}</div>',
                unsafe_allow_html=True)


def big_number(label: str, value: str, sub_html: str = "") -> None:
    """Headline figure. ``sub_html`` may contain <b> tags."""
    st.markdown(f'<div class="bignum"><div class="lbl">{_e(label)}</div>'
                f'<div class="num">{_e(value)}</div><div class="sub">{sub_html}</div></div>',
                unsafe_allow_html=True)


def callout(text_html: str) -> None:
    """A short finding or caveat. ``text_html`` may contain <b> tags only."""
    st.markdown(f'<div class="callout">{text_html}</div>', unsafe_allow_html=True)


_STATE_TAGS = {"empty": ("No data", INK_2), "warning": ("Note", STATUS["warning"]),
               "error": ("Error", STATUS["error"]), "coverage": ("Coverage", STATUS["warning"])}


def state(kind: str, text: str) -> None:
    """Empty, warning, error or coverage-warning message. The kind is always
    written out, so colour is never the only signal."""
    tag, color = _STATE_TAGS[kind]
    st.markdown(f'<div class="state"><span class="tag" style="color:{color}">{_e(tag)}</span>'
                f'{_e(text)}</div>', unsafe_allow_html=True)


def identity(name: str, meta: str = "", color: Optional[str] = None) -> None:
    """Player name block: colour chip (when the player is a series), name, one meta line."""
    chip = f'<i class="chip" style="background:{color}"></i>' if color else ""
    st.markdown(f'<div class="ident">{chip}<span class="name">{_e(name)}</span>'
                f'{f"<span class=meta>{_e(meta)}</span>" if meta else ""}</div>',
                unsafe_allow_html=True)


def chart_note(n: Optional[str] = None, unit: Optional[str] = None,
               caveat: Optional[str] = None) -> None:
    """One line under a chart: sample size, unit and caveat."""
    parts = [p for p in (n, unit, caveat) if p]
    if parts:
        st.markdown(f'<div class="chart-note">{_e(" · ".join(parts))}</div>',
                    unsafe_allow_html=True)


def leader(a, b, lower_better: bool = False, threshold: float = DIFF_THRESHOLD) -> str:
    """"a", "b" or "" (no lead): differences under ``threshold`` (relative to the
    larger value) are not called a lead."""
    if a is None or b is None or a != a or b != b or a == b:
        return ""
    scale = max(abs(a), abs(b))
    if scale and abs(a - b) / scale < threshold:
        return ""
    return "a" if (a < b) == lower_better else "b"


def versus(name_a: str, name_b: str, rows: list[dict]) -> None:
    """Two-player scorecard.

    rows: dicts with label, a, b (numbers or None), fmt (format spec),
    lower_better (bool), neutral (bool: never call a lead) and threshold
    (relative difference below which neither value is lit; default 2%).
    """
    body = []
    for r in rows:
        a, b = r.get("a"), r.get("b")
        spec = r.get("fmt", ",.2f")

        def show(v):
            return "-" if v is None or v != v else format(v, spec)

        win = "" if r.get("neutral") else leader(a, b, bool(r.get("lower_better")),
                                                  r.get("threshold", DIFF_THRESHOLD))
        top = max([abs(v) for v in (a, b) if v is not None and v == v] or [1]) or 1
        wa = 0 if a is None or a != a else max(3, 100 * abs(a) / top)
        wb = 0 if b is None or b != b else max(3, 100 * abs(b) / top)
        body.append(
            f'<div class="vs-row">'
            f'<div class="vs-side a"><span class="vs-val {"win" if win == "a" else ""}">{_e(show(a))}</span>'
            f'<div class="vs-track"><div class="vs-fill {"win" if win == "a" else ""}" '
            f'style="width:{wa:.0f}%;background:{PLAYER_A}"></div></div></div>'
            f'<div class="vs-lbl">{_e(r["label"])}</div>'
            f'<div class="vs-side b"><div class="vs-track"><div class="vs-fill {"win" if win == "b" else ""}" '
            f'style="width:{wb:.0f}%;background:{PLAYER_B}"></div></div>'
            f'<span class="vs-val {"win" if win == "b" else ""}">{_e(show(b))}</span></div>'
            f"</div>")
    st.markdown(
        f'<div class="vs"><div class="vs-head">'
        f'<div class="vs-name a"><i style="background:{PLAYER_A}"></i><span>{_e(name_a)}</span></div>'
        f'<div class="vs-mid">v</div>'
        f'<div class="vs-name b"><span>{_e(name_b)}</span><i style="background:{PLAYER_B}"></i></div>'
        f'</div>{"".join(body)}</div>', unsafe_allow_html=True)


def forecast(label: str, value: float, low: Optional[float] = None, high: Optional[float] = None,
             *, unit: str = "", digits: int = 1, color: str = INK_2, scale_max: Optional[float] = None) -> str:
    """HTML for one forecast with its 80% range (when calibrated), as a value,
    a range line and a bar. Returned as HTML so callers can lay several out."""
    has_range = low is not None and high is not None and low == low and high == high
    suffix = f" {_e(unit)}" if unit else ""
    rng = (f'<span class="rng">80% range {low:.{digits}f}\u2013{high:.{digits}f}{suffix}</span>'
           if has_range else "")
    bar = ""
    if has_range:
        top = scale_max or max(high, value) * 1.1 or 1
        left, width = 100 * low / top, 100 * (high - low) / top
        tick = min(100, 100 * value / top)
        bar = (f'<div class="bar"><div class="span" style="left:{left:.1f}%;width:{width:.1f}%;'
               f'background:{color}"></div><div class="tick" style="left:calc({tick:.1f}% - 1px);'
               f'background:{color}"></div></div>')
    return (f'<div class="fc"><div class="lbl">{_e(label)}</div><div class="row">'
            f'<span class="val">{value:.{digits}f}</span>{rng}</div>{bar}</div>')


def html_block(markup: str) -> None:
    """Render component HTML returned by functions such as ``forecast``."""
    st.markdown(markup, unsafe_allow_html=True)


def sidebar_brand() -> None:
    """Wordmark above the navigation (st.logo), built by scripts/build_wordmark.py."""
    from pathlib import Path

    logo = Path(__file__).resolve().parents[2] / "assets" / "wordmark.svg"
    if logo.is_file():
        st.logo(str(logo), size="large")
