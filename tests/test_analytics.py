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
                                  "phases", "positions", "models", "data", "profile",
                                  "explorer"])
def test_dashboard_pages_render(page: str) -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=120)
    at.run()
    if page != "home":
        at.switch_page(f"dashboard/{page}.py")
        at.run()
    assert not at.exception, [e.value for e in at.exception]


# ---------------------------------------------------------------------------
# match phases: dismissals of the non-striker (audit finding B2)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def phase_conn(tmp_path_factory) -> sqlite3.Connection:
    """One IPL match: A Bat faces two powerplay balls and two death balls;
    A Two never faces but is run out at the non-striker's end in the death."""
    from tests.test_cricsheet_reader import INFO, MODERN_HEADER, modern_row

    tmp = tmp_path_factory.mktemp("phases")
    folder = tmp / "raw" / "IPL"
    folder.mkdir(parents=True)
    rows = [
        modern_row("500", "0.1", "A Bat", 4),
        modern_row("500", "0.2", "A Bat", 1),
        modern_row("500", "16.1", "A Bat", 6),
        modern_row("500", "16.2", "A Bat", 0, wicket="run out", out="A Two",
                   fielder="B Bowl"),
    ]
    (folder / "500.csv").write_text(MODERN_HEADER + "\n" + "\n".join(rows) + "\n",
                                    encoding="utf-8")
    (folder / "500_info.csv").write_text(INFO.format(a="India", b="Australia", mid="500",
                                                     target=12), encoding="utf-8")
    result = build_database(tmp / "raw", tmp / "cricket.db",
                            sources=[Source("IPL", "IPL", "modern")])
    c = sqlite3.connect(result.db_path)
    yield c
    c.close()


def test_phase_counts_non_striker_run_out(phase_conn) -> None:
    f = q.Filters(indian_only=False)
    df = q.batting_by_phase(phase_conn, pid(phase_conn, "A Two"), f).set_index("phase")
    # A Two faced no ball, but was out in the death overs
    assert list(df.index) == ["death"]
    assert df.loc["death", "outs"] == 1 and df.loc["death", "balls"] == 0


def test_phase_outs_reconcile_with_career_outs(phase_conn) -> None:
    f = q.Filters(indian_only=False)
    for name in ("A Bat", "A Two"):
        player = pid(phase_conn, name)
        career = q.batting_summary(phase_conn, player, f).set_index("competition")
        phases = q.batting_by_phase(phase_conn, player, f)
        assert phases["outs"].sum() == career.loc["All", "outs"]
        assert phases["runs"].sum() == career.loc["All", "runs"]


def test_phase_leaderboard_counts_non_striker_dismissal(phase_conn) -> None:
    f = q.Filters(indian_only=False)
    # A Bat faced death balls and was not out; the run out belongs to A Two,
    # who faced no death ball, so A Two is not on a balls-faced leaderboard.
    lb = q.phase_leaderboard(phase_conn, f, "death", "bat", min_balls=0).set_index("name")
    assert lb.loc["A Bat", "outs"] == 0
    assert "A Two" not in lb.index


# ---------------------------------------------------------------------------
# provenance and coverage (Data & methodology page)
# ---------------------------------------------------------------------------

def test_build_writes_provenance_meta(conn) -> None:
    meta = q.meta(conn)
    assert meta["schema_version"] == "2"
    assert meta["source"].startswith("Cricsheet")
    assert meta["downloaded_on"] == "unknown"          # fixture has no SOURCE.json
    assert meta["first_match_date"] <= meta["last_match_date"]
    assert meta["built_at"].endswith("Z")


def test_meta_reads_source_json(tmp_path) -> None:
    import json
    from tests.test_cricsheet_reader import write_modern
    raw = tmp_path / "raw"
    write_modern(raw / "IPL", "700", a="Mumbai Indians", b="Chennai Super Kings")
    (raw / "SOURCE.json").write_text(json.dumps({"downloaded_on": "2026-12-16",
                                                 "urls": ["https://example.org/a.zip"]}))
    db = build_database(raw, tmp_path / "c.db", sources=[Source("IPL", "IPL", "modern")]).db_path
    with sqlite3.connect(db) as c:
        meta = q.meta(c)
    assert meta["downloaded_on"] == "2026-12-16"
    assert json.loads(meta["download_urls"]) == ["https://example.org/a.zip"]


def test_meta_missing_table_returns_empty() -> None:
    assert q.meta(sqlite3.connect(":memory:")) == {}


def test_coverage_queries(conn) -> None:
    by_year = q.coverage_by_year(conn)
    assert set(by_year["competition"]) == {"IPL", "SMAT", "T20I"}
    assert by_year["matches"].sum() == 3
    seasons = q.coverage_by_season(conn)
    assert seasons["matches"].sum() == 3 and "partial" in seasons
    short = q.shortened_matches(conn)
    assert short["matches"].sum() == 3
    # every synthetic match has a 1-3 ball first innings: flagged as short
    assert short["short_first_innings"].sum() == 3
