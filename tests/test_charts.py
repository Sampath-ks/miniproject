"""Chart helpers: the Phase 4 chart defects (audit B3-B6) stay fixed."""

import pandas as pd
import pytest

from src.dashboard import common, theme


@pytest.fixture
def yearly():
    return pd.DataFrame({"year": list(range(2006, 2027)), "runs": range(100, 2200, 100)})


def test_year_axis_is_numeric_not_rotated_categories(yearly):  # B3
    for fig in (common.bar(yearly, "year", "runs"), common.line(yearly, "year", "runs")):
        ax = fig.layout.xaxis
        assert ax.type == "linear"
        assert ax.tickformat == "d"
        assert ax.dtick == 5          # 20 seasons -> a tick every 5 years
        assert ax.range[0] < 2006 and ax.range[1] > 2026


@pytest.mark.parametrize("span,step", [(3, 1), (10, 2), (20, 5)])
def test_year_tick_step_scales_with_span(span, step):
    df = pd.DataFrame({"year": range(2010, 2011 + span), "v": 1.0})
    assert common.bar(df, "year", "v").layout.xaxis.dtick == step


def test_axes_reserve_room_for_labels():  # B4
    df = pd.DataFrame({"competition": ["IPL", "SMAT", "T20I"], "runs": [10.0, 20.0, 30.0]})
    fig = common.bar(df, "competition", "runs")
    assert fig.layout.xaxis.automargin and fig.layout.yaxis.automargin
    assert fig.layout.xaxis.type == "category"


def test_legend_has_no_title_and_clears_the_chart_title():  # B5
    df = pd.DataFrame({"competition": ["IPL", "IPL"], "player": ["A", "B"], "avg": [30.0, 40.0]})
    fig = common.bar(df, "competition", "avg", color="player", barmode="group")
    assert fig.layout.legend.title.text in ("", None)
    assert fig.layout.showlegend
    assert fig.layout.margin.t >= 72     # title row + legend row above the plot
    single = common.bar(df.head(1), "competition", "avg")
    assert not single.layout.showlegend and single.layout.margin.t < 72


def test_value_labels_have_headroom():
    df = pd.DataFrame({"name": ["A", "B"], "runs": [13299, 11356]})
    h = common.hbar(df, "runs", "name")
    assert h.layout.xaxis.range[1] == pytest.approx(13299 * common.HBAR_HEADROOM)
    v = common.bar(df, "name", "runs")
    assert v.layout.yaxis.range[1] == pytest.approx(13299 * common.HEADROOM)


def test_stacked_bars_are_not_given_label_headroom():
    df = pd.DataFrame({"year": [2020, 2020], "c": ["IPL", "SMAT"], "m": [5, 7]})
    fig = common.bar(df, "year", "m", color="c", barmode="stack", labels=False)
    assert fig.layout.yaxis.range is None


def test_share_bars_replace_donuts():  # B6, F4
    df = pd.DataFrame({"t": ["caught", "bowled", "lbw", "run out", "stumped", "hit wicket", "x"],
                       "count": [60, 20, 8, 6, 3, 2, 1]})
    fig = common.share_bars(df, "t", "count")
    trace = fig.data[0]
    assert trace.type == "bar" and trace.orientation == "h"
    assert list(trace.y)[-1] == "other"          # tail folded, 6 rows at most
    assert len(trace.y) == 6
    assert sum(trace.x) == pytest.approx(100)
    assert trace.text[0] == "60%"


def test_share_bars_keep_a_given_order():
    df = pd.DataFrame({"phase": ["death", "powerplay", "middle"], "runs": [10, 30, 60]})
    fig = common.share_bars(df, "phase", "runs", color_map=theme.PHASE,
                            order=["powerplay", "middle", "death"])
    assert list(fig.data[0].y) == ["powerplay", "middle", "death"]
    assert list(fig.data[0].marker.color) == [theme.PHASE[p] for p in ["powerplay", "middle", "death"]]


def test_lines_are_straight(yearly):
    fig = common.line(yearly, "year", "runs")
    assert all(t.line.shape == "linear" for t in fig.data)


def test_no_donut_helper_left():
    assert not hasattr(common, "donut")


def test_heatmap_labels_sit_on_their_cells():
    z = pd.DataFrame([[120.0, None], [140.0, 180.0]], index=[2008, 2009],
                     columns=["powerplay", "death"])
    text = z.apply(lambda c: c.map(lambda v: "" if pd.isna(v) else f"{v:.0f}"))
    fig = common.heatmap(z, text, text)
    anns = fig.layout.annotations
    assert len(anns) == 3                                   # the empty cell gets no label
    assert {(a.x, a.y) for a in anns} == {(0, 0), (0, 1), (1, 1)}
    assert list(fig.data[0].y) == ["2008", "2009"]


def test_heatmap_label_colour_contrasts_with_fill():
    for fill in ("#16263A", "#9DC8F7", "#E76624", "#2A323D"):
        ink = common.label_color(fill)
        ratio = ((max(common._luminance(ink), common._luminance(fill)) + 0.05)
                 / (min(common._luminance(ink), common._luminance(fill)) + 0.05))
        assert ratio >= 4.5, (fill, ink, ratio)


def test_csv_download_helpers():
    assert common.file_slug("V Kohli", "batting-innings") == "v-kohli_batting-innings"
    assert common.to_csv(pd.DataFrame({"a": [1]})).startswith(b"\xef\xbb\xbfa")
