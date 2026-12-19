"""Render PDF pages to PNG contact sheets for visual inspection: python sheets.py <pdf> <outdir> [per_sheet] [zoom]"""

import sys
from pathlib import Path

import pymupdf
from PIL import Image

pdf, outdir = sys.argv[1], Path(sys.argv[2])
per = int(sys.argv[3]) if len(sys.argv) > 3 else 6
zoom = float(sys.argv[4]) if len(sys.argv) > 4 else 0.9
outdir.mkdir(parents=True, exist_ok=True)
doc = pymupdf.open(pdf)
imgs = []
for i, page in enumerate(doc):
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
    imgs.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
cols = 3 if per >= 6 else per
for s in range(0, len(imgs), per):
    grp = imgs[s : s + per]
    w, h = grp[0].size
    rows = (len(grp) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w + (cols - 1) * 8, rows * h + (rows - 1) * 8), (120, 120, 120))
    for j, im in enumerate(grp):
        sheet.paste(im, ((j % cols) * (w + 8), (j // cols) * (h + 8)))
    sheet.save(outdir / f"sheet_{s // per + 1:02d}.png")
print(len(imgs), "pages")
