"""Design-system checks: contrast, config/token agreement, motion and selector rules."""

from __future__ import annotations

import re
from pathlib import Path

try:                        # Python 3.11+
    import tomllib

    def _toml(text: str) -> dict:
        return tomllib.loads(text)
except ModuleNotFoundError:  # Python 3.10: Streamlit ships the toml package
    import toml

    def _toml(text: str) -> dict:
        return toml.loads(text)

import pytest

from src.dashboard import theme

ROOT = Path(__file__).resolve().parents[1]


def _lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


GROUNDS = {"canvas": theme.CANVAS, "surface": theme.SURFACE, "raised": theme.RAISED,
           "sidebar": theme.SIDEBAR}
TEXT = {"ink": theme.INK, "ink_2": theme.INK_2, "ink_3": theme.INK_3, "accent": theme.ACCENT,
        "warning": theme.STATUS["warning"], "error": theme.STATUS["error"]}


@pytest.mark.parametrize("text", TEXT)
@pytest.mark.parametrize("ground", GROUNDS)
def test_text_tokens_pass_wcag_aa(text, ground) -> None:
    assert contrast(TEXT[text], GROUNDS[ground]) >= 4.5


def test_reading_text_passes_aaa() -> None:
    for ground in GROUNDS.values():
        assert contrast(theme.INK, ground) >= 7
        assert contrast(theme.INK_2, ground) >= 7


@pytest.mark.parametrize("color", theme.SERIES[:3])
def test_competition_colours_visible_on_surface(color) -> None:
    assert contrast(color, theme.SURFACE) >= 3


def test_accent_label_on_accent_fill() -> None:
    assert contrast(theme.CANVAS, theme.ACCENT) >= 4.5


def test_config_matches_tokens() -> None:
    cfg = _toml((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))["theme"]
    assert cfg["backgroundColor"].upper() == theme.CANVAS.upper()
    assert cfg["secondaryBackgroundColor"].upper() == theme.SURFACE.upper()
    assert cfg["textColor"].upper() == theme.INK.upper()
    assert cfg["primaryColor"].upper() == theme.ACCENT.upper()
    assert cfg["borderColor"].upper() == theme.BORDER.upper()
    assert cfg["sidebar"]["backgroundColor"].upper() == theme.SIDEBAR.upper()
    assert [c.upper() for c in cfg["chartCategoricalColors"]] == [c.upper() for c in theme.SERIES]


def test_no_entrance_animations() -> None:
    # content that animates in on every rerun reads as lag (audit F6)
    assert "@keyframes" not in theme._CSS
    assert "animation:" not in theme._CSS


def test_streamlit_selectors_are_few_and_listed() -> None:
    # audit F5: Streamlit internals are styled in one documented place only
    # every Streamlit selector is one of these documented hooks (see "Streamlit hooks"
    # in theme.py); a new one must be added here on purpose
    allowed = {'[data-testid="stMainBlockContainer"]', '[data-testid="stMultiSelectTagsContainer"]',
               '[data-testid="stSidebarNavLink"]', '[data-testid="stBaseButton-primary"]'}
    hooks = set(re.findall(r'\[data-(?:testid|baseweb)[^\]]*\]|\[class\*=', theme._CSS))
    assert hooks <= allowed, hooks - allowed
    assert "[class*=" not in theme._CSS           # never generated class names


def test_no_tracked_capitals() -> None:
    assert "text-transform: uppercase" not in theme._CSS


@pytest.mark.parametrize("a,b,lower,expected", [
    (135.14, 135.45, False, ""),      # 0.2% apart: not a lead (audit B10)
    (42.49, 30.45, False, "a"),
    (7.9, 8.4, True, "a"),            # economy: lower is better
    (10, 10, False, ""),
    (None, 3, False, ""),
    (float("nan"), 3, False, ""),
])
def test_scorecard_lead_threshold(a, b, lower, expected) -> None:
    assert theme.leader(a, b, lower) == expected


def test_forecast_shows_range_only_when_given() -> None:
    assert "80% range" not in theme.forecast("Runs", 30.0)
    html = theme.forecast("Runs", 30.0, 3, 75, unit="runs", digits=0)
    assert "80% range 3\u201375 runs" in html


def test_wordmark_asset_exists_and_is_outlined() -> None:
    svg = (ROOT / "assets" / "wordmark.svg").read_text(encoding="utf-8")
    assert "<text" not in svg          # outlines, so no web font is needed
    assert 'aria-label="Cricket Analytics"' in svg


def test_keyboard_focus_has_a_visible_ring() -> None:
    # 2px accent outline (8.3:1 on the darkest surface) on keyboard focus only
    assert "a:focus-visible:focus-visible" in theme._CSS and "button:focus-visible:focus-visible" in theme._CSS
    assert f"outline: 2px solid {theme.ACCENT}" in theme._CSS
    assert ":focus {" not in theme._CSS          # mouse focus is left alone


def test_filter_chips_are_neutral_and_readable() -> None:
    # Streamlit's default (white on the accent) is about 2:1; ink on raised is 13:1
    assert contrast(theme.INK, theme.RAISED) >= 7
    assert f"background: {theme.RAISED}; color: {theme.INK}" in theme._CSS


def test_motion_is_gated() -> None:
    css = theme._CSS
    press = css.index("transform: scale(.97)")
    assert css.rfind("prefers-reduced-motion: no-preference", 0, press) != -1
    assert "transition: all" not in css and "ease-in;" not in css


def test_primary_button_text_is_readable() -> None:
    # Streamlit draws white on the accent (about 2:1); the theme sets canvas-dark text
    assert contrast(theme.CANVAS, theme.ACCENT) >= 4.5
    assert '[data-testid="stBaseButton-primary"]' in theme._CSS
