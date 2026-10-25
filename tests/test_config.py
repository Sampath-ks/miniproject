"""Unit tests for configuration path resolution and validation."""

from __future__ import annotations

import os
from pathlib import Path
from unittest import mock

import pytest

from src.config import AppConfig, load_dotenv_file


def test_default_config_resolution(tmp_path: Path) -> None:
    """Verify default paths resolve correctly relative to base_dir."""
    with mock.patch.dict(os.environ, {}, clear=True):
        cfg = AppConfig.from_env(base_dir=tmp_path)

        assert cfg.project_root == tmp_path
        assert cfg.dataset_dir == (tmp_path / "data" / "raw").resolve()
        assert cfg.reports_dir == (tmp_path / "reports").resolve()
        assert cfg.processed_dir == (tmp_path / "data" / "processed").resolve()
        assert cfg.default_sample_size == 50
        assert not cfg.is_dataset_available()


def test_custom_env_vars_override(tmp_path: Path) -> None:
    """Verify environment variables override defaults cleanly."""
    custom_raw = tmp_path / "custom_cricket"
    custom_reports = tmp_path / "custom_reports"
    custom_processed = tmp_path / "custom_proc"

    env_vars = {
        "CRICKET_DATA_DIR": str(custom_raw),
        "CRICKET_REPORTS_DIR": str(custom_reports),
        "CRICKET_PROCESSED_DIR": str(custom_processed),
        "CRICKET_INSPECT_SAMPLE_SIZE": "120",
    }

    with mock.patch.dict(os.environ, env_vars, clear=True):
        cfg = AppConfig.from_env(base_dir=tmp_path)

        assert cfg.dataset_dir == custom_raw.resolve()
        assert cfg.reports_dir == custom_reports.resolve()
        assert cfg.processed_dir == custom_processed.resolve()
        assert cfg.default_sample_size == 120


def test_dotenv_file_parsing(tmp_path: Path) -> None:
    """Verify lightweight .env loader parses keys, values, and comments."""
    dotenv_file = tmp_path / ".env"
    dotenv_file.write_text(
        "# Comment line\n"
        "CRICKET_DATA_DIR=custom/dataset/path\n"
        'CRICKET_REPORTS_DIR="quoted/reports/path"\n'
        "CRICKET_INSPECT_SAMPLE_SIZE=75\n"
        "INVALID_LINE_WITHOUT_EQUALS\n"
        "\n",
        encoding="utf-8",
    )

    with mock.patch.dict(os.environ, {}, clear=True):
        loaded = load_dotenv_file(dotenv_file)
        assert loaded["CRICKET_DATA_DIR"] == "custom/dataset/path"
        assert loaded["CRICKET_REPORTS_DIR"] == "quoted/reports/path"
        assert loaded["CRICKET_INSPECT_SAMPLE_SIZE"] == "75"

        cfg = AppConfig.from_env(base_dir=tmp_path, env_file=dotenv_file)
        assert cfg.dataset_dir == (tmp_path / "custom" / "dataset" / "path").resolve()
        assert cfg.reports_dir == (tmp_path / "quoted" / "reports" / "path").resolve()
        assert cfg.default_sample_size == 75


def test_ensure_directories(tmp_path: Path) -> None:
    """Verify operational directories are created when requested."""
    reports_target = tmp_path / "new_reports"
    proc_target = tmp_path / "new_proc"

    cfg = AppConfig(
        project_root=tmp_path,
        dataset_dir=tmp_path / "raw",
        reports_dir=reports_target,
        processed_dir=proc_target,
        default_sample_size=20,
    )

    assert not reports_target.exists()
    assert not proc_target.exists()

    cfg.ensure_directories()

    assert reports_target.is_dir()
    assert proc_target.is_dir()
