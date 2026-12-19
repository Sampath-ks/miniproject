"""Build Project_Report.pdf: front matter (title, abstract, contents) + body, two-pass contents."""

import html
import re
import subprocess
import sys
from pathlib import Path

from pypdf import PdfReader, PdfWriter

from common import number
from content import ABSTRACT, KEYWORDS, META

HERE = Path(__file__).parent
ROOT = HERE.parent
ASSETS = ROOT / "assets"
OUT = HERE / "out"
OUT.mkdir(exist_ok=True)

CSS = """
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body { font-family: 'Times New Roman', Times, serif; font-size: 12pt; line-height: 1.5; color: #000;
       text-align: justify; hyphens: auto; -webkit-print-color-adjust: exact; }
p { margin: 0 0 6pt 0; orphans: 3; widows: 3; }
code { font-family: 'Courier New', monospace; font-size: 10.5pt; }
.chap { break-before: page; text-align: center; font-size: 16pt; font-weight: bold; margin: 0 0 14pt 0;
        line-height: 1.3; text-transform: uppercase; }
.chap .n { display: block; }
h2 { font-size: 14pt; font-weight: bold; margin: 12pt 0 4pt 0; line-height: 1.3; break-after: avoid; text-align: left; }
ul, ol { margin: 0 0 6pt 0; padding-left: 22pt; }
li { margin: 0 0 2pt 0; }
.eq { text-align: center; margin: 2pt 0 4pt 0; white-space: pre; }
figure { margin: 8pt 0 8pt 0; text-align: center; break-inside: avoid; }
figure img { display: block; margin: 0 auto; }
figcaption, .tcap { font-size: 12pt; text-align: center; line-height: 1.3; margin-top: 4pt; }
.tcap { margin: 8pt 0 4pt 0; break-after: avoid; }
.lbl { font-weight: bold; }
table.t { border-collapse: collapse; width: 100%; font-size: 11pt; line-height: 1.25; margin: 0 0 10pt 0;
          break-inside: avoid; text-align: left; }
table.t th, table.t td { border: 0.75pt solid #000; padding: 2.5pt 5pt; vertical-align: top; }
table.t th { background: #e6e6e6; font-weight: bold; }
.tabwrap { break-inside: avoid; }
.grid { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 5pt 8pt; }
.grid img { width: 100%; border: 0.5pt solid #888; }
.grid .sc { font-size: 11pt; text-align: center; line-height: 1.2; margin-top: 1pt; }
.refs p { text-align: left; padding-left: 28pt; text-indent: -28pt; margin: 0 0 5pt 0; line-height: 1.35; }
"""


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", s)
    return s


def body_html(items, refs):
    h = []
    for it in items:
        t = it["t"]
        if t == "ch":
            h.append(
                f'<div class="chap" data-toc="{html.escape(it["title"])}"><span class="n">Chapter {it["num"]}</span>{html.escape(it["title"])}</div>'
            )
        elif t == "h2":
            h.append(f"<h2>{it['num']} {html.escape(it['title'])}</h2>")
        elif t == "p":
            h.append(f"<p>{inline(it['text'])}</p>")
        elif t in ("ul", "ol"):
            h.append(f"<{t}>" + "".join(f"<li>{inline(x)}</li>" for x in it["items"]) + f"</{t}>")
        elif t == "eq":
            h.append(f'<div class="eq">{html.escape(it["text"])}</div>')
        elif t == "fig":
            src = (ASSETS / f"{it['file']}.svg").as_uri()
            h.append(
                f'<figure><img src="{src}" style="width:{it["w"]}%"><figcaption><span class="lbl">Figure {it["num"]}:</span> {html.escape(it["cap"])}</figcaption></figure>'
            )
        elif t == "figgrid":
            cells = "".join(
                f'<div><img src="{(ASSETS / (f + ".jpg")).as_uri()}"><div class="sc">{html.escape(c)}</div></div>'
                for f, c in it["cells"]
            )
            h.append(
                f'<figure><div class="grid">{cells}</div><figcaption><span class="lbl">Figure {it["num"]}:</span> {html.escape(it["cap"])}</figcaption></figure>'
            )
        elif t == "tab":
            cols = "".join(f'<col style="width:{w}%">' for w in it["w"])
            head = "".join(f"<th>{html.escape(x)}</th>" for x in it["head"])
            rows = "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>" for r in it["rows"])
            h.append(
                f'<div class="tabwrap"><div class="tcap"><span class="lbl">Table {it["num"]}:</span> {html.escape(it["cap"])}</div>'
                f'<table class="t"><colgroup>{cols}</colgroup><tr>{head}</tr>{rows}</table></div>'
            )
    h.append('<div class="chap" data-toc="References">References</div><div class="refs">')
    for i, r in enumerate(refs, 1):
        h.append(f"<p>[{i}]&nbsp;&nbsp;{html.escape(r)}</p>")
    h.append("</div>")
    return (
        f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{''.join(h)}</body></html>"
    )


def title_html():
    m = META
    studs = "".join(
        f"<tr><td style='text-align:left;padding-right:28pt'>{html.escape(n)}</td><td>{html.escape(u)}</td></tr>"
        for n, u in m["students"]
    )
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}
    .tp {{ text-align:center; line-height:1.35; }} .tp p {{ text-align:center; margin:0 0 6pt 0; }}
    .big {{ font-size:20pt; font-weight:bold; margin-top:4pt !important; }} .sub {{ font-size:14pt; font-weight:bold; }}
    .logo {{ width:110pt; height:110pt; border:1pt dashed #000; margin:12pt auto; display:flex; align-items:center; justify-content:center; font-size:11pt; }}
    table.s {{ margin:4pt auto 10pt auto; border-collapse:collapse; font-size:12pt; }}
    </style></head><body><div class="tp">
    <p style="font-size:13pt">{html.escape(m["university"])}</p>
    <p style="margin-top:14pt">A Mini Project Report on</p>
    <p class="big">{html.escape(m["title"])}</p>
    <p class="sub">{html.escape(m["subtitle"])}</p>
    <p style="margin-top:14pt">Submitted in partial fulfilment of the requirements for the award of the degree of</p>
    <p><b>[Degree Name]</b> in <b>[Branch Name]</b></p>
    <p style="margin-top:12pt">Submitted by</p>
    <table class="s">{studs}</table>
    <p>Under the guidance of</p>
    <p><b>{html.escape(m["guide"])}</b><br>{html.escape(m["guide_desig"])}</p>
    <div class="logo">[College Logo]</div>
    <p><b>{html.escape(m["dept"])}</b></p>
    <p><b>{html.escape(m["college"])}</b><br>{html.escape(m["place"])}</p>
    <p><b>{html.escape(m["year"])}</b></p>
    </div></body></html>"""


def abstract_html():
    ps = "".join(f"<p>{inline(p)}</p>" for p in ABSTRACT)
    return (
        f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>"
        f"<div class='chap' style='break-before:auto'>Abstract</div>{ps}"
        f"<p style='margin-top:10pt'><b>Keywords:</b> {html.escape(KEYWORDS)}</p></body></html>"
    )


def toc_html(toc, pages):
    rows = []
    for lvl, label, _key in toc + [(1, "References", "References")]:
        pg = pages.get(label, "")
        ind = "0" if lvl == 1 else "22pt"
        wt = "bold" if lvl == 1 else "normal"
        mt = "5pt" if lvl == 1 else "0"
        rows.append(
            f"<div class='tr' style='padding-left:{ind};font-weight:{wt};margin-top:{mt}'><span>{html.escape(label)}</span><span class='dots'></span><span>{pg}</span></div>"
        )
    front = [("Abstract", "i")]
    fr = "".join(
        f"<div class='tr' style='font-weight:bold'><span>{a}</span><span class='dots'></span><span>{b}</span></div>"
        for a, b in front
    )
    css = (
        CSS
        + """.tr { display:flex; align-items:baseline; font-size:12pt; line-height:1.28; }
    .dots { flex:1; border-bottom:1pt dotted #000; margin:0 4pt; transform:translateY(-3pt); }"""
    )
    return (
        f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{css}</style></head><body>"
        f"<div class='chap' style='break-before:auto;margin-bottom:8pt'>Table of Contents</div>{fr}{''.join(rows)}</body></html>"
    )


HEADER = """<div style="font-family:'Times New Roman',serif;font-size:10pt;width:100%;margin:0 1in 0 1.25in;
padding-bottom:3pt;border-bottom:0.6pt solid #000;display:flex;justify-content:space-between;">
<span>{left}</span><span>{right}</span></div>"""
FOOTER = """<div style="font-family:'Times New Roman',serif;font-size:10pt;width:100%;margin:0 1in 0 1.25in;
padding-top:3pt;border-top:0.6pt solid #000;display:flex;justify-content:space-between;">
<span>{left}</span><span>{right}</span></div>"""


def write(name, text):
    p = OUT / name
    p.write_text(text, encoding="utf-8")
    return p


def pdf(html_name, pdf_name, header, footer):
    hp = write(html_name.replace(".html", "_h.html"), header) if header else None
    fp = write(html_name.replace(".html", "_f.html"), footer) if footer else None
    subprocess.run(
        [
            "node",
            str(HERE / "pdf.mjs"),
            str(OUT / html_name),
            str(OUT / pdf_name),
            str(hp) if hp else "none",
            str(fp) if fp else "none",
        ],
        check=True,
        timeout=180,
    )
    return OUT / pdf_name


def find_pages(pdf_path, toc):
    texts = [re.sub(r"\s+", " ", p.extract_text() or "") for p in PdfReader(str(pdf_path)).pages]
    pages, start = {}, 0
    for lvl, label, key in toc + [(1, "References", "References")]:
        needle = "REFERENCES" if key == "References" else re.sub(r"\s+", " ", key)
        for i in range(start, len(texts)):
            if needle in texts[i]:
                pages[label] = i + 1
                start = i
                break
        else:
            print("NOT FOUND:", label, file=sys.stderr)
    return pages


def main():
    items, refs, toc = number()
    left, right = META["short"], f"Mini Project Report, {META['year']}"
    foot_left = f"Dept. of {META['dept']}, {META['college']}"
    write("body.html", body_html(items, refs))
    body = pdf(
        "body.html",
        "body.pdf",
        HEADER.format(left=left, right=right),
        FOOTER.format(left=html.escape(foot_left), right='<span class="pageNumber"></span>'),
    )
    pages = find_pages(body, toc)
    (OUT / "toc_pages.json").write_text(__import__("json").dumps(pages), encoding="utf-8")
    write("title.html", title_html())
    t = pdf("title.html", "title.pdf", None, None)
    write("abstract.html", abstract_html())
    a = pdf(
        "abstract.html",
        "abstract.pdf",
        HEADER.format(left=left, right=right),
        FOOTER.format(left=html.escape(foot_left), right="i"),
    )
    write("toc.html", toc_html(toc, pages))
    c = pdf(
        "toc.html",
        "toc.pdf",
        HEADER.format(left=left, right=right),
        FOOTER.format(left=html.escape(foot_left), right="ii"),
    )
    w = PdfWriter()
    counts = {}
    for part in (t, a, c, body):
        r = PdfReader(str(part))
        counts[part.name] = len(r.pages)
        for p in r.pages:
            w.add_page(p)
    w.add_metadata({"/Title": "Cricket Performance Analytics: Mini Project Report", "/Author": "[Student Names]"})
    final = ROOT / "Project_Report.pdf"
    with final.open("wb") as fh:
        w.write(fh)
    print(counts, "total", sum(counts.values()))
    print(pages)


if __name__ == "__main__":
    main()
