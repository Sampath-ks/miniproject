"""Tests for the Cricsheet CSV readers, source loading and match checks.

All fixtures are small synthetic files written to a temp directory, so the
tests never depend on the real dataset.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.ingestion.cricsheet_reader import (
    DELIVERY_COLUMNS,
    CricsheetFormatError,
    read_legacy_match,
    read_modern_match,
)
from src.ingestion.sources import LoadReport, Source, iter_matches, match_files
from src.ingestion.validation import check_match

INFO = """version,2.3.0
info,balls_per_over,6
info,team,{a}
info,team,{b}
info,gender,male
info,season,2024
info,date,2024/04/05
info,event,Test League
info,match_id,{mid}
info,venue,"Stadium, City"
info,umpire,U One
info,umpire,U Two
info,target_runs,2,{target}
info,winner,{a}
info,player,{a},A Bat
info,player,{a},A Two
info,player,{b},B Bowl
info,registry,people,A Bat,id_abat
info,registry,people,A Two,id_atwo
info,registry,people,B Bowl,id_bbowl
"""

MODERN_HEADER = ("match_id,season,start_date,venue,innings,ball,actual_delivery,batting_team,"
                 "bowling_team,striker,non_striker,bowler,runs_off_bat,extras,wides,noballs,"
                 "byes,legbyes,penalty,non_boundary,wicket_type,player_dismissed,"
                 "other_wicket_type,other_player_dismissed,fielder_1,fielder_2,fielder_3")


def modern_row(mid, ball, striker, runs, extras="0", wides="", wicket="", out="", fielder="",
               a="India", b="Australia"):
    return (f'{mid},2024,2024-04-05,"Stadium, City",1,{ball},{ball},{a},{b},{striker},A Two,'
            f"B Bowl,{runs},{extras},{wides},,,,,,{wicket},{out},,,{fielder},,")


def write_modern(folder: Path, mid: str, a="India", b="Australia") -> None:
    folder.mkdir(parents=True, exist_ok=True)
    rows = [
        modern_row(mid, "0.1", "A Bat", 4, a=a, b=b),
        modern_row(mid, "0.2", "A Bat", 0, extras="1", wides="1", a=a, b=b),
        modern_row(mid, "0.10", "A Bat", 0, wicket="caught", out="A Bat", fielder="B Bowl",
                   a=a, b=b),
    ]
    (folder / f"{mid}.csv").write_text(MODERN_HEADER + "\n" + "\n".join(rows) + "\n",
                                       encoding="utf-8")
    # 1st innings total = 4 + 1 wide = 5, so target = 6
    (folder / f"{mid}_info.csv").write_text(INFO.format(a=a, b=b, mid=mid, target=6),
                                            encoding="utf-8")


def write_legacy(folder: Path, mid: str, a="India", b="Australia") -> None:
    folder.mkdir(parents=True, exist_ok=True)
    info = INFO.replace("version,2.3.0", "version,1.8.0").format(a=a, b=b, mid=mid, target=6)
    balls = [
        f'ball,1,0.1,{a},A Bat,A Two,B Bowl,4,0,,,,,,"","",0.1,,,,',
        f'ball,1,0.2,{a},A Bat,A Two,B Bowl,0,1,1,,,,,"","",0.1,,,,',
        f'ball,1,0.3,{a},A Bat,A Two,B Bowl,0,0,,,,,,caught,A Bat,0.2,,B Bowl,,',
    ]
    (folder / f"{mid}.csv").write_text(info + "\n".join(balls) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------


def test_modern_reader_normalises(tmp_path: Path) -> None:
    write_modern(tmp_path, "100")
    rec = read_modern_match(tmp_path / "100.csv")

    assert list(rec.deliveries.columns) == DELIVERY_COLUMNS
    assert rec.teams == ["India", "Australia"]
    assert rec.dates == ["2024-04-05"]
    assert rec.info["venue"] == "Stadium, City"
    assert rec.info["target_runs"] == "6"
    assert rec.info["umpires"] == "U One; U Two"
    assert rec.registry["A Bat"] == "id_abat"
    assert ("Australia", "B Bowl") in rec.players
    # "0.10" must be the 10th delivery of over 0, not 0.1
    assert rec.deliveries["ball_in_over"].tolist() == [1, 2, 10]
    assert rec.deliveries["wides"].tolist() == [0, 1, 0]
    assert rec.deliveries.loc[2, "fielder_1"] == "B Bowl"
    assert check_match(rec) == []


def test_legacy_reader_matches_modern_shape(tmp_path: Path) -> None:
    write_legacy(tmp_path, "200")
    rec = read_legacy_match(tmp_path / "200.csv")

    assert list(rec.deliveries.columns) == DELIVERY_COLUMNS
    assert rec.source_format == "legacy"
    # bowling_team is not in legacy rows; it is derived from the two teams
    assert set(rec.deliveries["bowling_team"]) == {"Australia"}
    assert rec.deliveries.loc[2, "wicket_type"] == "caught"
    assert rec.deliveries.loc[2, "fielder_1"] == "B Bowl"
    assert rec.deliveries["wicket_type"].isna().sum() == 2  # "" becomes missing
    assert check_match(rec) == []


def test_modern_reader_requires_info_file(tmp_path: Path) -> None:
    write_modern(tmp_path, "300")
    (tmp_path / "300_info.csv").unlink()
    with pytest.raises(CricsheetFormatError):
        read_modern_match(tmp_path / "300.csv")


def test_check_match_flags_wrong_target(tmp_path: Path) -> None:
    write_modern(tmp_path, "400")
    info = tmp_path / "400_info.csv"
    info.write_text(info.read_text().replace("target_runs,2,6", "target_runs,2,99"))
    issues = check_match(read_modern_match(tmp_path / "400.csv"))
    assert any("does not match target" in i for i in issues)


def test_match_files_skips_non_match_files(tmp_path: Path) -> None:
    write_modern(tmp_path, "7")
    write_modern(tmp_path, "12")
    for extra in ("all_matches.csv", "README.txt", "LICENSE.txt"):
        (tmp_path / extra).write_text("x")
    assert [p.name for p in match_files(tmp_path)] == ["7.csv", "12.csv"]


def test_iter_matches_dedupes_and_filters(tmp_path: Path) -> None:
    write_modern(tmp_path / "WC", "500")                       # India, modern
    write_legacy(tmp_path / "ALL", "500")                      # same match again
    write_legacy(tmp_path / "ALL", "501", a="England", b="Australia")  # no India
    write_legacy(tmp_path / "ALL", "502")                      # India, new
    (tmp_path / "ALL" / "503.csv").write_text("garbage\n")     # unreadable

    sources = [Source("WC", "T20I", "modern", require_team="India"),
               Source("ALL", "T20I", "legacy", require_team="India")]
    report = LoadReport()
    loaded = list(iter_matches(tmp_path, sources=sources, report=report))

    assert [(m.folder, m.record.source_match_id) for m in loaded] == [("WC", "500"),
                                                                      ("ALL", "502")]
    assert report.skipped_duplicate == {"ALL": 1}
    assert report.skipped_filtered == {"ALL": 1}
    assert len(report.errors) == 1 and "503.csv" in report.errors[0]
