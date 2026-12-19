"""Build Project_Report.docx from the same content as the PDF (python-docx)."""

import json
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from common import number
from content import ABSTRACT, KEYWORDS, META

HERE = Path(__file__).parent
ROOT = HERE.parent
ASSETS = ROOT / "assets"
TEXT_W = 8.27 - 1.25 - 1.0  # inches
FONT = "Times New Roman"
FIG_SCALE = 0.85  # Word sets 1.5 lines taller than CSS; slightly smaller diagrams keep the page count


# ------------------------------------------------------------------ helpers
def set_font(run, size=None, bold=None, italic=None, name=FONT):
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(a), name)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic


def fmt(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, spacing=1.5, before=0, after=6, keep=False):
    pf = p.paragraph_format
    p.alignment = align
    pf.line_spacing = spacing
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    if keep:
        pf.keep_with_next = True
    return p


def rich(p, text, size=12):
    """`code` -> Courier New, *x* -> italic."""
    for tok in re.split(r"(`[^`]+`|\*[^*]+\*)", text):
        if not tok:
            continue
        if tok.startswith("`"):
            set_font(p.add_run(tok[1:-1]), 10.5, name="Courier New")
        elif tok.startswith("*"):
            set_font(p.add_run(tok[1:-1]), size, italic=True)
        else:
            set_font(p.add_run(tok), size)


def field(p, instr, size=10):
    r = p.add_run()
    set_font(r, size)
    b = OxmlElement("w:fldChar")
    b.set(qn("w:fldCharType"), "begin")
    r._r.append(b)
    r2 = p.add_run()
    set_font(r2, size)
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = instr
    r2._r.append(it)
    r3 = p.add_run()
    set_font(r3, size)
    s = OxmlElement("w:fldChar")
    s.set(qn("w:fldCharType"), "separate")
    r3._r.append(s)
    r4 = p.add_run("1")
    set_font(r4, size)
    r5 = p.add_run()
    set_font(r5, size)
    e = OxmlElement("w:fldChar")
    e.set(qn("w:fldCharType"), "end")
    r5._r.append(e)


def border(p, side):
    ppr = p._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    el = OxmlElement(f"w:{side}")
    for k, v in (("w:val", "single"), ("w:sz", "4"), ("w:space", "1"), ("w:color", "000000")):
        el.set(qn(k), v)
    bdr.append(el)
    ppr.append(bdr)


def pgnum(section, fmt_, start):
    el = OxmlElement("w:pgNumType")
    el.set(qn("w:fmt"), fmt_)
    el.set(qn("w:start"), str(start))
    section._sectPr.append(el)


def header_footer(section, foot_kind):
    for hf, is_head in ((section.header, True), (section.footer, False)):
        hf.is_linked_to_previous = False
        p = hf.paragraphs[0]
        p.text = ""
        fmt(p, WD_ALIGN_PARAGRAPH.LEFT, 1.0, 0, 0)
        p.paragraph_format.tab_stops.add_tab_stop(Inches(TEXT_W), WD_TAB_ALIGNMENT.RIGHT)
        if is_head:
            set_font(p.add_run(f"{META['short']}\tMini Project Report, {META['year']}"), 10)
            border(p, "bottom")
        else:
            set_font(p.add_run(f"Dept. of {META['dept']}, {META['college']}\t"), 10)
            field(p, "PAGE", 10)
            border(p, "top")


def cell_shade(cell, color="E6E6E6"):
    tcpr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), color)
    tcpr.append(sh)


def no_borders(table):
    tblpr = table._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for s in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{s}")
        e.set(qn("w:val"), "nil")
        b.append(e)
    tblpr.append(b)


def caption(doc, label, text, before=2, after=10):
    p = fmt(doc.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, 1.15, before, after)
    set_font(p.add_run(label + " "), 12, bold=True)
    set_font(p.add_run(text), 12)
    return p


# ------------------------------------------------------------------ document
def main():
    items, refs, toc = number()
    pages = json.loads((HERE / "out" / "toc_pages.json").read_text())
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = FONT
    st.font.size = Pt(12)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    for name, size in (("Heading 1", 16), ("Heading 2", 14)):
        h = doc.styles[name]
        h.font.name = FONT
        h.font.size = Pt(size)
        h.font.bold = True
        h.font.color.rgb = RGBColor(0, 0, 0)
        h.font.italic = False
        rpr = h.element.get_or_add_rPr()
        rf = rpr.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts")
            rpr.insert(0, rf)
        for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rf.set(qn(a), FONT)
        for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
            if rf.get(qn(a)) is not None:
                del rf.attrib[qn(a)]

    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.27), Inches(11.69)
    sec.left_margin, sec.right_margin = Inches(1.25), Inches(1.0)
    sec.top_margin = sec.bottom_margin = Inches(1.0)
    sec.header_distance = sec.footer_distance = Inches(0.5)
    sec.different_first_page_header_footer = True
    pgnum(sec, "lowerRoman", 0)
    header_footer(sec, "roman")

    # ---- title page
    m = META

    def tp(text, size=12, bold=False, before=0, after=6):
        p = fmt(doc.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, 1.3, before, after)
        set_font(p.add_run(text), size, bold=bold)
        return p

    tp(m["university"], 13)
    tp("A Mini Project Report on", before=14)
    tp(m["title"], 20, True)
    tp(m["subtitle"], 14, True)
    tp("Submitted in partial fulfilment of the requirements for the award of the degree of", before=12)
    tp("[Degree Name] in [Branch Name]", bold=True)
    tp("Submitted by", before=10)
    for n, u in m["students"]:
        tp(f"{n}    {u}", after=0)
    tp("Under the guidance of", before=10)
    tp(m["guide"], bold=True, after=0)
    tp(m["guide_desig"])
    lg = tp("[College Logo]", 11, before=10, after=10)
    for side in ("top", "bottom", "left", "right"):
        border(lg, side)
    lg.paragraph_format.left_indent = Inches(2.1)
    lg.paragraph_format.right_indent = Inches(2.1)
    tp(m["dept"], bold=True, after=2)
    tp(m["college"], bold=True, after=0)
    tp(m["place"])
    tp(m["year"], bold=True)
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    # ---- abstract
    def front_title(t):
        p = fmt(doc.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, 1.3, 0, 12)
        set_font(p.add_run(t.upper()), 16, bold=True)

    front_title("Abstract")
    for a in ABSTRACT:
        rich(fmt(doc.add_paragraph()), a)
    p = fmt(doc.add_paragraph(), before=8)
    set_font(p.add_run("Keywords: "), 12, bold=True)
    set_font(p.add_run(KEYWORDS), 12)
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    # ---- table of contents (pre-filled field; Word refreshes it on open)
    front_title("Table of Contents")
    # Word rebuilds the TOC with its built-in "toc 1/2" styles: define them so the refresh keeps one page
    for lvl in (1, 2):
        try:
            ts = doc.styles[f"toc {lvl}"]
        except KeyError:
            ts = doc.styles.add_style(f"toc {lvl}", WD_STYLE_TYPE.PARAGRAPH)
            # Word only reuses the style for its own TOC when it carries the built-in id
            ts.element.set(qn("w:styleId"), f"TOC{lvl}")
            ts.element.attrib.pop(qn("w:customStyle"), None)
        ts.base_style = doc.styles["Normal"]
        ts.font.name = FONT
        ts.font.size = Pt(12)
        ts.font.bold = lvl == 1
        tf = ts.paragraph_format
        tf.line_spacing = 1.0
        tf.space_before = Pt(3 if lvl == 1 else 0)
        tf.space_after = Pt(0)
        tf.left_indent = Inches(0 if lvl == 1 else 0.3)
        tf.tab_stops.add_tab_stop(Inches(TEXT_W), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    entries = (
        [(1, "Abstract", "i")]
        + [(lvl, label, str(pages.get(label, ""))) for lvl, label, _ in toc]
        + [(1, "References", str(pages.get("References", "")))]
    )
    for i, (lvl, label, pg) in enumerate(entries):
        p = fmt(doc.add_paragraph(style=f"toc {lvl}"), WD_ALIGN_PARAGRAPH.LEFT, 1.0, 3 if lvl == 1 else 0, 0)
        p.paragraph_format.tab_stops.add_tab_stop(Inches(TEXT_W), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        if lvl == 2:
            p.paragraph_format.left_indent = Inches(0.3)
        if i == 1:  # the field starts at the first chapter entry (Abstract is static)
            r = p.add_run()
            b = OxmlElement("w:fldChar")
            b.set(qn("w:fldCharType"), "begin")
            r._r.append(b)
            r2 = p.add_run()
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = ' TOC \\o "1-2" \\h \\z \\u '
            r2._r.append(it)
            r3 = p.add_run()
            s = OxmlElement("w:fldChar")
            s.set(qn("w:fldCharType"), "separate")
            r3._r.append(s)
        set_font(p.add_run(f"{label}\t{pg}"), 12, bold=(lvl == 1))
        if i == len(entries) - 1:
            r = p.add_run()
            e = OxmlElement("w:fldChar")
            e.set(qn("w:fldCharType"), "end")
            r._r.append(e)

    # ---- body section (arabic numbering from 1)
    body = doc.add_section(WD_SECTION.NEW_PAGE)
    body.different_first_page_header_footer = False
    pgnum(body, "decimal", 1)
    header_footer(body, "arabic")

    first_chapter = True
    for it in items:
        t = it["t"]
        if t == "ch":
            h = doc.add_heading(level=1)
            fmt(h, WD_ALIGN_PARAGRAPH.CENTER, 1.3, 0, 14)
            h.paragraph_format.page_break_before = not first_chapter
            first_chapter = False
            r = h.add_run(f"CHAPTER {it['num']}")
            set_font(r, 16, bold=True)
            r.add_break()
            set_font(h.add_run(it["title"].upper()), 16, bold=True)
        elif t == "h2":
            h = doc.add_heading(level=2)
            fmt(h, WD_ALIGN_PARAGRAPH.LEFT, 1.3, 12, 4, keep=True)
            set_font(h.add_run(f"{it['num']} {it['title']}"), 14, bold=True)
        elif t == "p":
            rich(fmt(doc.add_paragraph()), it["text"])
        elif t in ("ul", "ol"):
            for x in it["items"]:
                p = doc.add_paragraph(style="List Bullet" if t == "ul" else "List Number")
                rich(fmt(p, after=2), x)
        elif t == "eq":
            p = fmt(doc.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, 1.5, 0, 2)
            set_font(p.add_run(it["text"].replace("          ", "\u2003\u2003\u2003")), 12)
        elif t == "fig":
            p = fmt(doc.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, 1.0, 6, 0, keep=True)
            p.add_run().add_picture(
                str(ASSETS / f"{it['file']}.png"),
                width=Inches(
                    TEXT_W * it["w"] / 100 * (0.75 if it["file"] in ("fig_mae", "fig_coverage") else FIG_SCALE)
                ),
            )
            caption(doc, f"Figure {it['num']}:", it["cap"])
        elif t == "figgrid":
            tb = doc.add_table(rows=2 * 2, cols=3)
            tb.alignment = WD_TABLE_ALIGNMENT.CENTER
            no_borders(tb)
            for k, (f, c) in enumerate(it["cells"]):
                row, col = (k // 3) * 2, k % 3
                cp = fmt(tb.cell(row, col).paragraphs[0], WD_ALIGN_PARAGRAPH.CENTER, 1.0, 2, 0)
                cp.add_run().add_picture(str(ASSETS / f"{f}.jpg"), width=Inches(TEXT_W / 3 - 0.12))
                sp = fmt(tb.cell(row + 1, col).paragraphs[0], WD_ALIGN_PARAGRAPH.CENTER, 1.0, 0, 4)
                set_font(sp.add_run(c), 11)
            caption(doc, f"Figure {it['num']}:", it["cap"], before=4)
        elif t == "tab":
            caption(doc, f"Table {it['num']}:", it["cap"], before=8, after=4).paragraph_format.keep_with_next = True
            tb = doc.add_table(rows=1 + len(it["rows"]), cols=len(it["head"]))
            tb.style = "Table Grid"
            tb.alignment = WD_TABLE_ALIGNMENT.CENTER
            for j, w in enumerate(it["w"]):
                for row in tb.rows:
                    row.cells[j].width = Inches(TEXT_W * w / 100)
            for j, hd in enumerate(it["head"]):
                c = tb.rows[0].cells[j]
                cell_shade(c)
                set_font(fmt(c.paragraphs[0], WD_ALIGN_PARAGRAPH.LEFT, 1.0, 1, 1).add_run(hd), 11, bold=True)
            for i, r in enumerate(it["rows"], 1):
                for j, v in enumerate(r):
                    set_font(fmt(tb.rows[i].cells[j].paragraphs[0], WD_ALIGN_PARAGRAPH.LEFT, 1.0, 1, 1).add_run(v), 11)
            fmt(doc.add_paragraph(), after=0).paragraph_format.line_spacing = 0.6

    h = doc.add_heading(level=1)
    fmt(h, WD_ALIGN_PARAGRAPH.CENTER, 1.3, 0, 14)
    h.paragraph_format.page_break_before = True
    set_font(h.add_run("REFERENCES"), 16, bold=True)
    for i, r in enumerate(refs, 1):
        p = fmt(doc.add_paragraph(), WD_ALIGN_PARAGRAPH.LEFT, 1.0, 0, 4)
        p.paragraph_format.left_indent = Inches(0.4)
        p.paragraph_format.first_line_indent = Inches(-0.4)
        set_font(p.add_run(f"[{i}]\t{r}"), 12)
        p.paragraph_format.tab_stops.add_tab_stop(Inches(0.4))

    # (finalise_docx.ps1 then refreshes the contents in Word itself and saves, so no update prompt is needed)
    core = doc.core_properties
    core.title = "Cricket Performance Analytics: Mini Project Report"
    core.author = "[Student Names]"
    out = ROOT / "Project_Report.docx"
    doc.save(out)
    print("saved", out)


if __name__ == "__main__":
    main()
