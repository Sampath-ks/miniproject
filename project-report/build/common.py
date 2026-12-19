"""Numbering shared by the PDF and DOCX renderers: chapters, sections, figures, tables, citations."""

import re

from content import BODY, REFERENCES

CITE = re.compile(r"\[@([a-z0-9]+)\]")
FIGTOK = re.compile(r"\{fig:([a-z0-9_]+)\}")


def number():
    """Return (items, ref_order, fig_numbers, toc). items are dicts with resolved numbers."""
    ch = sec = fig = tab = 0
    fignum, items, toc = {}, [], []
    # pass 1: figure numbers (tokens may refer forward)
    for b in BODY:
        if b[0] == "ch":
            ch += 1
            fig = 0
        elif b[0] in ("fig", "figgrid"):
            fig += 1
            key = b[1] if b[0] == "fig" else "grid"
            fignum[key] = f"{ch}.{fig}"
    # citations in order of first appearance
    order = []
    for b in BODY:
        for s in _texts(b):
            for k in CITE.findall(s):
                if k not in order:
                    order.append(k)
    missing = [k for k in order if k not in REFERENCES]
    assert not missing, missing
    unused = [k for k in REFERENCES if k not in order]
    assert not unused, f"uncited references: {unused}"
    cnum = {k: i + 1 for i, k in enumerate(order)}

    def resolve(s):
        s = CITE.sub(lambda m: f"[{cnum[m.group(1)]}]", s)
        return FIGTOK.sub(lambda m: fignum[m.group(1)], s)

    ch = 0
    for b in BODY:
        t = b[0]
        if t == "ch":
            ch += 1
            sec = fig = tab = 0
            items.append({"t": "ch", "num": ch, "title": b[1]})
            toc.append((1, f"Chapter {ch}  {b[1]}", f"CHAPTER {ch}"))
        elif t == "h2":
            sec += 1
            items.append({"t": "h2", "num": f"{ch}.{sec}", "title": b[1]})
            toc.append((2, f"{ch}.{sec}  {b[1]}", f"{ch}.{sec} {b[1]}"))
        elif t == "p":
            items.append({"t": "p", "text": resolve(b[1])})
        elif t in ("ul", "ol"):
            items.append({"t": t, "items": [resolve(x) for x in b[1]]})
        elif t == "eq":
            items.append({"t": "eq", "text": b[1]})
        elif t == "fig":
            fig += 1
            items.append({"t": "fig", "file": b[1], "cap": b[2], "w": b[3], "num": f"{ch}.{fig}"})
        elif t == "figgrid":
            fig += 1
            items.append({"t": "figgrid", "cells": b[1], "cap": b[2], "num": f"{ch}.{fig}"})
        elif t == "tab":
            tab += 1
            items.append({"t": "tab", "cap": b[1], "head": b[2], "rows": b[3], "w": b[4], "num": f"{ch}.{tab}"})
    refs = [REFERENCES[k] for k in order]
    return items, refs, toc


def _texts(b):
    if b[0] == "p":
        return [b[1]]
    if b[0] in ("ul", "ol"):
        return b[1]
    return []
