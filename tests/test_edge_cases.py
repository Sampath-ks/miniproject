"""Zero-ball, zero-dismissal and empty-filter cases: rates must be missing
(not 0, not infinity) when their denominator is zero."""

import numpy as np
import pandas as pd

from src.analytics import queries as q
from tests.test_analytics import conn, phase_conn, pid  # noqa: F401  (fixtures)


def test_rates_with_zero_denominators():
    bat = q._rates_batting(pd.DataFrame({"runs": [0, 25], "balls": [0, 20], "outs": [1, 0]}))
    assert bat.loc[0, "average"] == 0.0            # out for 0 without facing
    assert np.isnan(bat.loc[0, "strike_rate"])     # no balls -> no strike rate
    assert np.isnan(bat.loc[1, "average"])         # never out -> no average
    bowl = q._rates_bowling(pd.DataFrame({"runs": [12], "balls": [6], "wickets": [0]}))
    assert bowl.loc[0, "economy"] == 12.0
    assert np.isnan(bowl.loc[0, "average"]) and np.isnan(bowl.loc[0, "strike_rate"])
    assert bowl.loc[0, "overs"] == "1.0"


def test_run_out_without_facing_a_ball(phase_conn):  # noqa: F811
    """A Two is run out at the non-striker's end having faced nothing."""
    s = q.batting_summary(phase_conn, pid(phase_conn, "A Two"), q.Filters())
    total = s.set_index("competition").loc["All"]
    assert (total["balls"], total["outs"]) == (0, 1)
    assert np.isnan(total["strike_rate"])


def test_bowler_without_a_credited_wicket(phase_conn):  # noqa: F811
    """The only wicket in the match is a run out, which is not the bowler's."""
    s = q.bowling_summary(phase_conn, pid(phase_conn, "B Bowl"), q.Filters())
    total = s.set_index("competition").loc["All"]
    assert total["wickets"] == 0
    assert np.isnan(total["average"]) and np.isnan(total["strike_rate"])


def test_no_competition_selected_means_all(conn):  # noqa: F811
    batter = pid(conn, "A Bat")
    everything = q.Filters(competitions=("IPL", "SMAT", "T20I"))
    none_chosen = q.Filters(competitions=())
    a = q.batting_summary(conn, batter, everything).set_index("competition")
    b = q.batting_summary(conn, batter, none_chosen).set_index("competition")
    pd.testing.assert_frame_equal(a, b)


def test_empty_results_keep_their_columns(conn):  # noqa: F811
    f = q.Filters(year_from=1990, year_to=1990)
    board = q.batting_leaderboard(conn, f, 0)
    assert board.empty and {"average", "strike_rate"} <= set(board.columns)
    assert q.matchup_matrix(conn, f, [pid(conn, "A Bat")], [pid(conn, "B Bowl")]).empty
