"""Recent form (src/analytics/form.py) and the Phase 5 queries."""

import numpy as np
import pandas as pd
import pytest

from src.analytics import form
from src.analytics import queries as q
from tests.test_analytics import conn, pid  # noqa: F401  (module-scoped fixture)


def _bat(runs, balls, outs):
    return pd.DataFrame({"runs": runs, "balls": balls,
                         "dismissal": ["caught" if o else "not out" for o in outs]})


def test_batting_form_windows_and_record():
    inns = _bat([10] * 15 + [50] * 5, [10] * 15 + [25] * 5, [1] * 20)
    df = form.batting_form(inns).set_index("window")
    assert list(df.index) == ["Last 5", "Last 10", "Last 20", form.RECORD]
    assert df.loc["Last 5", "runs"] == 250 and df.loc["Last 5", "strike_rate"] == 200.0
    assert df.loc[form.RECORD, "innings"] == 20
    assert df.loc[form.RECORD, "strike_rate"] == pytest.approx(400 * 100 / 275, abs=0.01)
    assert df.loc["Last 5", "sr_vs_record"] == pytest.approx(200 - 145.45, abs=0.01)
    assert df.loc[form.RECORD, "sr_vs_record"] == 0


def test_window_is_skipped_without_enough_innings():
    df = form.batting_form(_bat([5] * 7, [5] * 7, [1] * 7))
    assert list(df["window"]) == ["Last 5", form.RECORD]


def test_not_outs_do_not_count_as_dismissals():
    df = form.batting_form(_bat([30, 40, 20, 10, 5], [20] * 5, [0, 0, 1, 1, 1]))
    rec = df.set_index("window").loc[form.RECORD]
    assert rec["outs"] == 3 and rec["average"] == pytest.approx(105 / 3, abs=0.01)


def test_no_dismissals_gives_no_average():
    df = form.batting_form(_bat([30] * 5, [20] * 5, [0] * 5))
    assert np.isnan(df.iloc[0]["average"])


def test_bowling_form():
    inns = pd.DataFrame({"balls": [24] * 10, "runs": [24] * 5 + [36] * 5,
                         "wickets": [2] * 5 + [0] * 5})
    df = form.bowling_form(inns).set_index("window")
    assert df.loc["Last 5", "economy"] == 9.0 and df.loc[form.RECORD, "economy"] == 7.5
    assert df.loc["Last 5", "econ_vs_record"] == 1.5
    assert np.isnan(df.loc["Last 5", "average"])          # no wickets
    assert df.loc[form.RECORD, "wickets_per_innings"] == 1.0


def test_empty_innings():
    assert form.batting_form(_bat([], [], [])).empty


# ---------------------------------------------------------------- queries

def test_bowling_innings_in_date_order(conn):  # noqa: F811
    df = q.bowling_innings(conn, pid(conn, "B Bowl"), q.Filters())
    assert len(df) == 3 and df["date"].is_monotonic_increasing
    assert df["wickets"].sum() == 3


def test_player_identity(conn):  # noqa: F811
    who = q.player_identity(conn, pid(conn, "A Bat"))
    assert who["name"] == "A Bat" and who["matches"] == 3
    assert set(who["competitions"]) == {"IPL", "SMAT", "T20I"}
    assert who["indian"] is True


def test_phase_by_year(conn):  # noqa: F811
    bat = q.phase_by_year(conn, pid(conn, "A Bat"), q.Filters(), "bat")
    assert bat["balls"].sum() == 6 and bat["runs"].sum() == 12
    assert set(bat["phase"]) == {"powerplay"}
    bowl = q.phase_by_year(conn, pid(conn, "B Bowl"), q.Filters(), "bowl")
    assert bowl["balls"].sum() == 6 and bowl["runs"].sum() == 15


def test_matchup_matrix_matches_head_to_head(conn):  # noqa: F811
    a, b = pid(conn, "A Bat"), pid(conn, "B Bowl")
    m = q.matchup_matrix(conn, q.Filters(), [a], [b])
    h = q.head_to_head(conn, a, b, q.Filters()).set_index("competition").loc["All"]
    assert len(m) == 1
    row = m.iloc[0]
    assert (row["balls"], row["runs"], row["dismissals"]) == (h["balls"], h["runs"],
                                                              h["dismissals"])
    assert q.matchup_matrix(conn, q.Filters(), [], [b]).empty


# ---------------------------------------------------------------- heatmap grids

def test_season_phase_grid_blanks_small_cells():
    from src.analytics import grids
    df = pd.DataFrame({"year": [2020, 2020, 2021], "phase": ["powerplay", "death", "powerplay"],
                       "runs": [60, 10, 45], "balls": [40, 8, 30], "value": [150.0, 125.0, 150.0]})
    g = grids.season_phase_grid(df, ["powerplay", "middle", "death"], 30, "Strike rate", 0)
    assert g.z.shape == (2, 3) and g.cells == 2
    assert np.isnan(g.z.at[2020, "death"])                  # 8 balls < 30
    assert "below the 30-ball minimum" in g.hover.at[2020, "death"]
    assert g.text.at[2021, "powerplay"] == "150" and g.text.at[2020, "middle"] == ""


def test_matchup_grid_centres_on_pooled_strike_rate():
    from src.analytics import grids
    m = pd.DataFrame({"batter": ["A", "A", "B"], "bowler": ["X", "Y", "X"],
                      "balls": [20, 20, 5], "runs": [30, 20, 10], "dismissals": [1, 0, 0],
                      "strike_rate": [150.0, 100.0, 200.0]})
    g = grids.matchup_grid(m, ["A", "B"], ["X", "Y"], 18)
    assert g.centre == pytest.approx(125.0)                  # 50 runs / 40 balls
    assert g.z.at["A", "X"] == pytest.approx(25.0) and g.z.at["A", "Y"] == pytest.approx(-25.0)
    assert np.isnan(g.z.at["B", "X"]) and "below the 18-ball minimum" in g.hover.at["B", "X"]
    assert "never met" in g.hover.at["B", "Y"]
    assert g.cells == 2
