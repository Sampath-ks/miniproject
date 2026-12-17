"""Build the sidebar wordmark (assets/wordmark.svg) with the text as outlines.

st.logo shows the logo as an <img>, which cannot use web fonts, so the letters
are converted to SVG paths once, here. Development-only: needs fontTools and
the Inter font file (SIL Open Font License), neither of which the app itself
uses. A variable Inter file is instanced at Bold, display optical size:

    pip install fonttools
    python scripts/build_wordmark.py path/to/Inter[opsz,wght].ttf
"""

from __future__ import annotations

import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

OUT = Path(__file__).resolve().parents[1] / "assets" / "wordmark.svg"
TEXT = "Cricket Analytics"
INK, ACCENT = "#F5F5F7", "#30D158"   # theme.INK, theme.ACCENT
HEIGHT = 32          # st.logo size="large" is 32 px tall at most
CAP = 15.0           # cap height in px
MARK_W = 22          # stumps mark width
GAP = 10             # between mark and text
TRACK = -0.35        # tight tracking, as display type wants at this weight


def text_path(font_file: str) -> tuple[str, float]:
    font = TTFont(font_file)
    if "fvar" in font:   # variable font: fix Bold at the display optical size
        from fontTools.varLib.instancer import instantiateVariableFont
        axes = {a.axisTag: a for a in font["fvar"].axes}
        loc = {"wght": 700}
        if "opsz" in axes:
            loc["opsz"] = axes["opsz"].maxValue
        font = instantiateVariableFont(font, loc)
    glyphs = font.getGlyphSet()
    cmap = font.getBestCmap()
    hmtx = font["hmtx"]
    cap = font["OS/2"].sCapHeight or font["head"].unitsPerEm * 0.7
    scale = CAP / cap
    baseline = (HEIGHT + CAP) / 2
    x = MARK_W + GAP
    parts = []
    for ch in TEXT:
        name = cmap[ord(ch)]
        pen = SVGPathPen(glyphs)
        # font units -> px, y flipped
        glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x, baseline)))
        if pen.getCommands():
            parts.append(pen.getCommands())
        x += hmtx[name][0] * scale + TRACK
    return " ".join(parts), x


def stumps() -> str:
    # three stumps under a bail: a small, cricket-specific mark
    top, bottom = (HEIGHT - CAP) / 2, (HEIGHT + CAP) / 2
    bars = "".join(f'<rect x="{2 + i * 8}" y="{top + 4}" width="3" height="{bottom - top - 4}" rx="1"/>'
                   for i in range(3))
    bail = f'<rect x="1" y="{top}" width="21" height="2.4" rx="1.2"/>'
    return f'<g fill="{ACCENT}">{bail}{bars}</g>'


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    path, width = text_path(sys.argv[1])
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.1f} {HEIGHT}" '
           f'width="{width:.1f}" height="{HEIGHT}" role="img" aria-label="{TEXT}">'
           f'{stumps()}<path fill="{INK}" d="{path}"/></svg>\n')
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(svg, encoding="utf-8")
    print(f"wrote {OUT} ({len(svg):,} bytes, {width:.0f}x{HEIGHT})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
