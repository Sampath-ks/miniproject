"""Tests for analytics queries (synthetic DB) and a dashboard smoke test."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from src.analytics import queries as q
from src.database.build import build_database
from src.ingestion.sources import Source
from tests.test_cricsheet_reader import write_legacy, write_modern

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def conn(tmp_path_factory) -> sqlite3.Connection:
    tmp = tmp_path_factory.mktemp("analytics")
    raw = tmp / "raw"
    write_modern(raw / "IPL", "100", a="Mumbai Indians", b="Chennai Super Kings")
    write_modern(raw / "SMAT", "300", a="Mumbai", b="Delhi")
    write_legacy(raw / "T20", "200")  # India v Australia, 2024
    sources = [Source("IPL", "IPL", "modern"), Source("SMAT", "SMAT", "modern"),
               Source("T20", "T20I", "legacy", require_team="India")]
    result = build_database(raw, tmp / "cricket.db", sources=sources)
    c = sqlite3.connect(result.db_path)
    yield c
    c.close()


def pid(conn, name: str) -> int:
    return conn.execute("SELECT player_id FROM players WHERE name = ?", (name,)).fetchone()[0]


def test_filters_where_clause() -> None:
    sql, params = q.Filters(competitions=("IPL", "T20I"), year_from=2020, year_to=2024).where()
    assert "BETWEEN ? AND ?" in sql and "code IN (?,?)" in sql
    assert params == [2020, 2024, "IPL", "T20I"]


def test_batting_summary_by_competition(conn) -> None:
    df = q.batting_summary(conn, pid(conn, "A Bat"), q.Filters())
    rows = df.set_index("competition")
    assert set(rows.index) == {"IPL", "SMAT", "T20I", "All"}
    assert rows.loc["All", "runs"] == 12 and rows.loc["All", "balls"] == 6
    assert rows.loc["All", "average"] == 4.0          # 12 runs / 3 dismissals
    assert rows.loc["All", "strike_rate"] == 200.0


def test_competition_filter(conn) -> None:
    df = q.batting_summary(conn, pid(conn, "A Bat"), q.Filters(competitions=("IPL",)))
    assert df.set_index("competition").loc["All", "runs"] == 4


def test_year_filter_excludes_everything(conn) -> None:
    f = q.Filters(year_from=1990, year_to=1990)
    assert q.batting_summary(conn, pid(conn, "A Bat"), f)["innings"].fillna(0).sum() == 0
    assert q.matchups(conn, pid(conn, "A Bat"), f).empty
    assert q.head_to_head(conn, pid(conn, "A Bat"), pid(conn, "B Bowl"), f).empty


def test_indian_only_players(conn) -> None:
    # every synthetic player played SMAT or for India except none -> all Indian here;
    # with indian_only=False the list must be at least as long
    indian = q.players(conn, q.Filters(indian_only=True))
    everyone = q.players(conn, q.Filters(indian_only=False))
    assert set(indian["player_id"]) <= set(everyone["player_id"])
    assert "A Bat" in set(everyone["name"])


def test_bowling_summary_and_phase(conn) -> None:
    bowler = pid(conn, "B Bowl")
    total = q.bowling_summary(conn, bowler, q.Filters()).set_index("competition").loc["All"]
    assert (total["wickets"], total["runs"], total["balls"]) == (3, 15, 6)
    assert total["economy"] == 15.0 and total["overs"] == "1.0"
    phases = q.bowling_by_phase(conn, bowler, q.Filters())
    assert phases["phase"].tolist() == ["powerplay"]


def test_head_to_head(conn) -> None:
    df = q.head_to_head(conn, pid(conn, "A Bat"), pid(conn, "B Bowl"), q.Filters())
    total = df.set_index("competition").loc["All"]
    assert (total["balls"], total["runs"], total["dismissals"]) == (6, 12, 3)
    assert total["matches"] == 3


def test_best_position_uses_impact() -> None:
    df = pd.DataFrame({
        "position": [1, 2, 3],
        "innings": [10, 10, 2],
        "average": [30.0, 40.0, 90.0],
        "strike_rate": [150.0, 130.0, 200.0],
    })
    best = q.best_position(df, min_innings=5)
    assert best["position"] == 2           # 40*130 > 30*150; #3 has too few innings
    assert q.best_position(df, min_innings=50) is None


@pytest.mark.skipif(not (PROJECT_ROOT / "data/processed/cricket.db").is_file(),
                    reason="real database not built")
@pytest.mark.parametrize("page", ["home", "batting", "bowling", "compare", "matchups",
                                  "phases", "positions", "models"])
def test_dashboard_pages_render(page: str) -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=120)
    at.run()
    if page != "home":
        at.switch_page(f"dashboard/{page}.py")
        at.run()
    assert not at.exception, [e.value for e in at.exception]
