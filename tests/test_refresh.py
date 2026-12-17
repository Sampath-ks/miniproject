"""scripts/refresh.py: unsafe archives are refused and a failed run never
replaces the working database, model or raw data."""

from __future__ import annotations

import argparse
import io
import sqlite3
import sys
import zipfile
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import refresh  # noqa: E402
from tests.test_cricsheet_reader import write_modern  # noqa: E402


def _zip(members: dict) -> zipfile.ZipFile:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return zipfile.ZipFile(io.BytesIO(buf.getvalue()))


def test_safe_members_keeps_flat_csv_and_txt():
    zf = _zip({"100.csv": "x", "100_info.csv": "x", "README.txt": "x", "logo.png": "x"})
    assert sorted(m.filename for m in refresh.safe_members(zf)) == ["100.csv", "100_info.csv",
                                                                   "README.txt"]


@pytest.mark.parametrize("bad", ["../evil.csv", "sub/100.csv", "/abs.csv", "..\\evil.csv"])
def test_safe_members_refuses_paths(bad):
    with pytest.raises(refresh.RefreshError):
        refresh.safe_members(_zip({bad: "x"}))


@pytest.fixture
def raw(tmp_path) -> Path:
    r = tmp_path / "source_raw"
    write_modern(r / "IPL", "100", a="Mumbai Indians", b="Chennai Super Kings")
    write_modern(r / "SMAT", "300", a="Mumbai", b="Delhi")
    write_modern(r / "T20I", "200")      # India v Australia
    return r


@pytest.fixture
def live(tmp_path) -> refresh.Paths:
    """A fake working copy with recognisable contents."""
    root = tmp_path / "data"
    paths = refresh.Paths(raw=root / "raw", db=root / "processed" / "cricket.db",
                          model=root / "processed" / "models" / "performance.joblib",
                          data_root=root)
    paths.raw.mkdir(parents=True)
    (paths.raw / "old.txt").write_text("old raw")
    paths.db.parent.mkdir(parents=True)
    paths.db.write_bytes(b"old database")
    paths.model.parent.mkdir(parents=True)
    paths.model.write_bytes(b"old model")
    return paths


def _args(raw, work, promote=True):
    return argparse.Namespace(promote=promote, package=False, accept_changes=False,
                              raw_dir=raw, work=work)


def test_check_database_passes_a_good_build_and_flags_an_empty_table(raw, tmp_path):
    db = tmp_path / "c.db"
    refresh.build(raw, db)
    assert refresh.check_database(db) == []
    with sqlite3.connect(db) as c:
        c.execute("DELETE FROM bowling_stats")
    assert "bowling_stats is empty" in refresh.check_database(db)


def test_failed_training_leaves_the_working_copy_alone(raw, live, tmp_path, monkeypatch):
    def boom(cand):
        raise refresh.RefreshError("training failed")
    monkeypatch.setattr(refresh, "train", boom)
    monkeypatch.setattr(refresh, "compare_with", lambda *a: {})   # old db is not a real db
    with pytest.raises(refresh.RefreshError):
        refresh.run(_args(raw, tmp_path / "work"), live)
    assert live.db.read_bytes() == b"old database"
    assert live.model.read_bytes() == b"old model"
    assert (live.raw / "old.txt").read_text() == "old raw"
    assert not list(live.db.parent.glob("*.bak"))


def test_without_promote_nothing_is_replaced(raw, live, tmp_path, monkeypatch):
    monkeypatch.setattr(refresh, "train", lambda cand: cand.model.write_bytes(b"new model") or {})
    monkeypatch.setattr(refresh, "compare_with", lambda *a: {})
    assert refresh.run(_args(raw, tmp_path / "work", promote=False), live) == 0
    assert live.db.read_bytes() == b"old database"
    assert (tmp_path / "work" / "cricket.db").is_file()


def test_promote_backs_up_then_swaps(raw, live, tmp_path, monkeypatch):
    monkeypatch.setattr(refresh, "train", lambda cand: cand.model.write_bytes(b"new model") or {})
    monkeypatch.setattr(refresh, "compare_with", lambda *a: {})
    assert refresh.run(_args(raw, tmp_path / "work"), live) == 0
    with sqlite3.connect(live.db) as c:                       # the new database is in place
        assert c.execute("SELECT COUNT(*) FROM matches").fetchone()[0] == 3
    assert live.model.read_bytes() == b"new model"
    backups = {p.name for p in live.db.parent.rglob("*.bak")}
    assert any(n.startswith("cricket_") for n in backups)
    assert any(n.startswith("performance_") for n in backups)
    archived = list(live.data_root.glob("raw_archive_*"))
    assert len(archived) == 1 and (archived[0] / "old.txt").read_text() == "old raw"
    assert (live.raw / "IPL").is_dir()


def test_refuses_to_reuse_a_work_folder(raw, live, tmp_path, monkeypatch):
    monkeypatch.setattr(refresh, "train", lambda cand: {})
    monkeypatch.setattr(refresh, "compare_with", lambda *a: {})
    refresh.run(_args(raw, tmp_path / "work", promote=False), live)
    with pytest.raises(refresh.RefreshError):
        refresh.run(_args(raw, tmp_path / "work", promote=False), live)
