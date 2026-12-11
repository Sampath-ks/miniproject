"""Tests for unpacking deploy artifacts on a fresh machine."""

from __future__ import annotations

import gzip
from pathlib import Path

from src.dashboard import bootstrap


def test_ensure_artifacts_unpacks_missing_files(tmp_path: Path, monkeypatch) -> None:
    deploy = tmp_path / "deploy"
    deploy.mkdir()
    with gzip.open(deploy / "cricket.db.gz", "wb") as f:
        f.write(b"sqlite bytes")
    (deploy / "performance.joblib").write_bytes(b"model bytes")

    db = tmp_path / "processed" / "cricket.db"
    model = tmp_path / "processed" / "models" / "performance.joblib"
    monkeypatch.setattr(bootstrap, "DEPLOY_DB", deploy / "cricket.db.gz")
    monkeypatch.setattr(bootstrap, "DEPLOY_MODEL", deploy / "performance.joblib")
    monkeypatch.setattr(bootstrap, "DB_PATH", db)
    monkeypatch.setattr(bootstrap, "MODEL_PATH", model)

    assert bootstrap.ensure_artifacts() == ["database unpacked", "model copied"]
    assert db.read_bytes() == b"sqlite bytes"
    assert model.read_bytes() == b"model bytes"
    assert not db.with_suffix(".db.tmp").exists()

    # existing local files are never overwritten
    db.write_bytes(b"local build")
    assert bootstrap.ensure_artifacts() == []
    assert db.read_bytes() == b"local build"
