"""Tests for the SQLite build and the statistics derived from deliveries."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from src.database import stats
from src.database.build import build_database
from src.ingestion.sources import Source
from tests.test_cricsheet_reader import write_legacy, write_modern


@pytest.fixture
def db(tmp_path: Path) -> sqlite3.Connection:
    raw = tmp_path / "raw"
    write_modern(raw / "IPL", "100", a="Kings XI Punjab", b="Mumbai Indians")
    write_modern(raw / "IPL", "101", a="Punjab Kings", b="Mumbai Indians")
    write_legacy(raw / "T20", "200")                       # India v Australia
    write_legacy(raw / "T20", "201", a="England", b="Australia")  # filtered out
    sources = [Source("IPL", "IPL", "modern"),
               Source("T20", "T20I", "legacy", require_team="India")]
    result = build_database(raw, tmp_path / "out" / "cricket.db", sources=sources)
    conn = sqlite3.connect(result.db_path)
    yield conn
    conn.close()


def one(conn, sql, *args):
    return conn.execute(sql, args).fetchone()


def test_tables_and_counts(db) -> None:
    assert one(db, "SELECT COUNT(*) FROM competitions")[0] == 2
    assert one(db, "SELECT COUNT(*) FROM matches")[0] == 3
    # Kings XI Punjab and Punjab Kings are one team; plus Mumbai, India, Australia
    assert one(db, "SELECT COUNT(*) FROM teams")[0] == 4
    # same Cricsheet ids in every file -> 3 players, not 9
    assert one(db, "SELECT COUNT(*) FROM players")[0] == 3
    assert one(db, "SELECT COUNT(*) FROM players WHERE needs_review = 1")[0] == 0
    assert one(db, "PRAGMA foreign_key_check") is None


def test_innings_totals(db) -> None:
    runs, wkts, legal = one(db, """
        SELECT total_runs, wickets, legal_balls FROM innings i
        JOIN matches m USING (match_id) WHERE m.source_match_id = '100'""")
    assert (runs, wkts, legal) == (5, 1, 2)   # 4 + 1 wide; wide is not a legal ball


def test_batting_stats(db) -> None:
    row = one(db, """
        SELECT b.batting_position, b.runs, b.balls_faced, b.fours, b.is_out,
               b.dismissal_type, p2.name, b.strike_rate
        FROM batting_stats b
        JOIN players p ON p.player_id = b.player_id
        JOIN players p2 ON p2.player_id = b.dismissed_by_id
        JOIN matches m ON m.match_id = b.match_id
        WHERE p.name = 'A Bat' AND m.source_match_id = '100'""")
    assert row == (1, 4, 2, 1, 1, "caught", "B Bowl", 200.0)

    non_striker = one(db, """
        SELECT batting_position, runs, balls_faced, is_out FROM batting_stats b
        JOIN players p USING (player_id) JOIN matches m USING (match_id)
        WHERE p.name = 'A Two' AND m.source_match_id = '100'""")
    assert non_striker == (2, 0, 0, 0)


def test_bowling_stats(db) -> None:
    row = one(db, """
        SELECT legal_balls, runs_conceded, wickets, wides, dots, economy
        FROM bowling_stats b JOIN players p USING (player_id) JOIN matches m USING (match_id)
        WHERE p.name = 'B Bowl' AND m.source_match_id = '200'""")
    assert row == (2, 5, 1, 1, 1, 15.0)


def test_player_performance_aggregates_across_competitions(db) -> None:
    row = one(db, """
        SELECT matches, bat_innings, runs, balls_faced, not_outs, batting_average,
               batting_strike_rate
        FROM player_performance JOIN players USING (player_id) WHERE name = 'A Bat'""")
    # 3 matches (2 IPL + 1 T20I), 4 runs off 2 balls each, out every time
    assert row == (3, 3, 12, 6, 0, 4.0, 200.0)

    bowler = one(db, """
        SELECT wickets, runs_conceded, legal_balls_bowled, bowling_average, economy, best_bowling
        FROM player_performance JOIN players USING (player_id) WHERE name = 'B Bowl'""")
    assert bowler == (3, 15, 6, 5.0, 15.0, "1/5")


def test_rebuild_is_idempotent(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    write_modern(raw / "IPL", "100")
    sources = [Source("IPL", "IPL", "modern")]
    db_path = tmp_path / "cricket.db"
    build_database(raw, db_path, sources=sources)
    build_database(raw, db_path, sources=sources)
    with sqlite3.connect(db_path) as conn:
        assert one(conn, "SELECT COUNT(*) FROM matches")[0] == 1
        assert one(conn, "SELECT COUNT(*) FROM deliveries")[0] == 3
    assert not (tmp_path / "cricket.db.tmp").exists()


# ---------------------------------------------------------------------------
# rule-level checks on hand-made deliveries
# ---------------------------------------------------------------------------

def _deliveries(rows):
    cols = ["innings_id", "seq", "over_number", "striker_id", "non_striker_id", "bowler_id",
            "runs_off_bat", "extras", "wides", "noballs", "byes", "legbyes", "penalty",
            "wicket_type", "player_dismissed_id", "other_wicket_type",
            "other_player_dismissed_id"]
    d = pd.DataFrame(rows, columns=cols)
    d["is_legal"] = ((d["wides"] == 0) & (d["noballs"] == 0)).astype(int)
    return d


META = pd.DataFrame([{"innings_id": 1, "match_id": 1, "batting_team_id": 1,
                      "bowling_team_id": 2, "is_super_over": 0}])


def test_maiden_and_bowler_credit() -> None:
    # over 0: six dots by bowler 9 (a maiden, leg-byes don't spoil it);
    # over 1: run out off bowler 8 -> not a bowler wicket
    rows = [[1, i + 1, 0, 1, 2, 9, 0, 0, 0, 0, 0, 1 if i == 0 else 0, 0, None, None, None, None]
            for i in range(6)]
    rows[0][7] = 1  # extras = the leg-bye
    rows.append([1, 7, 1, 1, 2, 8, 1, 0, 0, 0, 0, 0, 0, "run out", 2, None, None])
    d = _deliveries(rows)
    bowl = stats.bowling_stats(d, META).set_index("player_id")
    assert bowl.loc[9, "maidens"] == 1
    assert bowl.loc[9, "runs_conceded"] == 0
    assert bowl.loc[8, "wickets"] == 0

    bat = stats.batting_stats(d, META).set_index("player_id")
    assert bat.loc[2, "is_out"] == 1 and pd.isna(bat.loc[2, "dismissed_by_id"])


def test_noball_counts_as_faced_but_not_legal() -> None:
    d = _deliveries([[1, 1, 0, 1, 2, 9, 4, 1, 0, 1, 0, 0, 0, None, None, None, None]])
    bat = stats.batting_stats(d, META).iloc[0]
    bowl = stats.bowling_stats(d, META).iloc[0]
    assert bat["balls_faced"] == 1 and bat["runs"] == 4
    assert bowl["legal_balls"] == 0 and bowl["runs_conceded"] == 5


def test_retired_hurt_is_not_out() -> None:
    d = _deliveries([[1, 1, 0, 1, 2, 9, 0, 0, 0, 0, 0, 0, 0, "retired hurt", 1, None, None]])
    bat = stats.batting_stats(d, META).set_index("player_id")
    assert bat.loc[1, "is_out"] == 0
    assert stats.innings_totals(d)["wickets"].iloc[0] == 0
