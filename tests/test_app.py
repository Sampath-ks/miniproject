"""Smoke and unit tests for minimal Streamlit app helpers."""

from __future__ import annotations

import json
from pathlib import Path

from app import load_latest_report


def test_load_latest_report_missing(tmp_path: Path) -> None:
    """Loading from a non-existent report path returns None gracefully."""
    missing = tmp_path / "non_existent_report.json"
    result = load_latest_report(missing)
    assert result is None


def test_load_latest_report_valid(tmp_path: Path) -> None:
    """Loading from a valid JSON report returns the deserialized dictionary."""
    report_file = tmp_path / "report.json"
    data = {"status": "ok", "inventory": {"total_json_files": 42}}
    report_file.write_text(json.dumps(data), encoding="utf-8")

    result = load_latest_report(report_file)
    assert result is not None
    assert result["inventory"]["total_json_files"] == 42
