"""Client-side components for the rebuilt interface (Streamlit components v2).

Streamlit re-renders a page by rerunning its script. A v2 component's element
is kept across those reruns and receives the new data in place, so motion in
these components starts from what is on screen (springs, reorders, counters)
instead of redrawing. Their HTML, CSS and JS live in ``src/dashboard/web``;
``motion.js`` is shared and prepended to each component's script.

Data passed in is built by our own Python from the database, never from user
input, and every string is set in the browser with ``textContent`` (not HTML).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

import streamlit as st

WEB = Path(__file__).resolve().parent / "web"


def _read(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


def _component(name: str, isolate: bool = True):
    """The mount command for ``web/<name>.js`` (+ ``.css`` if present)."""
    stamp = tuple((WEB / f).stat().st_mtime_ns for f in ("motion.js", f"{name}.js", f"{name}.css")
                  if (WEB / f).is_file())
    return _register(name, isolate, stamp, _runtime_id())


def _runtime_id() -> int:
    """The component registry belongs to the Streamlit runtime; tests start a
    new runtime per app, so registration is cached per runtime."""
    try:
        from streamlit.runtime import Runtime
        return id(Runtime.instance())
    except Exception:
        return 0


@lru_cache(maxsize=None)
def _register(name: str, isolate: bool, stamp: tuple, runtime: int):
    """Register once per runtime and file version (``stamp``: edits during
    development re-register instead of serving a stale script)."""
    css = _read(f"{name}.css") if (WEB / f"{name}.css").is_file() else None
    return st.components.v2.component(
        f"ci_{name}", html="<span hidden></span>",
        js=_read("motion.js") + "\n" + _read(f"{name}.js"), css=css,
        isolate_styles=isolate)


def overview(data: dict, key: str) -> Optional[dict[str, Any]]:
    """Mount one part of the Overview (``data["part"]``: "hero" or "board").
    Returns the action the visitor took (open a player or a page), if any."""
    result = _component("overview")(data=data, key=key, on_action_change=lambda: None)
    return getattr(result, "action", None)


def shell() -> None:
    """App chrome behaviour: sliding indicator on the top navigation and a short
    cross-fade when the page changes. Mounted once per run by app.py; renders
    nothing of its own."""
    _component("shell")(data={"v": 1}, key="ci_shell")


def inject_shell_css() -> None:
    """Apple Sports-inspired styling of Streamlit's own chrome (top bar,
    buttons, inputs, popover). Kept apart from theme._CSS, whose selector set
    is fixed by tests/test_theme.py."""
    st.html(f"<style>{_read('chrome.css')}</style>")
