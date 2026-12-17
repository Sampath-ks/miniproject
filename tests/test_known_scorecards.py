"""Regression checks against published scorecards.

Each figure below was checked against a public scorecard (sources cited per
test). They guard the whole pipeline: ingestion, cleaning, the database build
and the statistics. Skipped when the real database is not built (e.g. in CI).
"""

import sqlite3
from pathlib import Path

import pytest

from src.analytics import queries as q

DB = Path(__file__).resolve().parents[1] / "data" / "processed" / "cricket.db"
pytestmark = pytest.mark.skipif(not DB.is_file(), reason="real database not built")


@pytest.fixture(scope="module")
def conn():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    yield c
    c.close()


def _pid(conn, name):
    return conn.execute("SELECT player_id FROM players WHERE name = ?", (name,)).fetchone()[0]


def _innings(conn, name, date):
    return conn.execute("""
        SELECT b.runs, b.balls_faced, b.fours, b.sixes, b.is_out
        FROM batting_stats b JOIN matches m USING (match_id)
        WHERE b.player_id = ? AND m.match_date = ?""", (_pid(conn, name), date)).fetchone()


def test_kohli_ipl_2016_season(conn):
    """973 runs in 16 innings, average 81.08, strike rate 152.03, 4 hundreds, 7 fifties.
    Source: ESPNcricinfo IPL 2016 records (https://www.espncricinfo.com/series/ipl-2016-968923)
    and the 2016 IPL article on Wikipedia (https://en.wikipedia.org/wiki/2016_Indian_Premier_League)."""
    f = q.Filters(competitions=("IPL",), year_from=2016, year_to=2016, indian_only=False)
    s = q.batting_summary(conn, _pid(conn, "V Kohli"), f).set_index("competition").loc["All"]
    assert (s["innings"], s["runs"], s["balls"]) == (16, 973, 640)
    assert (s["average"], s["strike_rate"]) == (81.08, 152.03)
    assert (s["hundreds"], s["fifties"]) == (4, 7)


def test_mccullum_158_first_ipl_match(conn):
    """KKR v RCB, Bengaluru, 18 April 2008: B McCullum 158* off 73 balls, 10 fours, 13 sixes.
    Source: ESPNcricinfo scorecard (https://www.espncricinfo.com/ci/engine/match/335982.html)."""
    assert _innings(conn, "BB McCullum", "2008-04-18") == (158, 73, 10, 13, 0)


def test_rohit_118_indore_t20i(conn):
    """India v Sri Lanka, 2nd T20I, Indore, 22 December 2017: R Sharma 118 off 43 balls,
    12 fours, 10 sixes, out. Source: ESPNcricinfo scorecard
    (https://www.espncricinfo.com/series/sl-in-india-2017-18-1122718/india-vs-sri-lanka-2nd-t20i-1122730/full-scorecard)."""
    assert _innings(conn, "RG Sharma", "2017-12-22") == (118, 43, 12, 10, 1)
