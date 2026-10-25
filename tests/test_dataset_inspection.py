"""Unit tests for dataset inspection engine."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.ingestion.inspect_dataset import DatasetInspector, inspect_directory


def test_missing_directory(tmp_path: Path) -> None:
    """Inspector should gracefully report non-existent directories without crashing."""
    missing_dir = tmp_path / "does_not_exist"
    inspector = DatasetInspector(dataset_dir=missing_dir)
    report = inspector.inspect()

    assert not report.dataset_exists
    assert not report.is_directory
    assert report.inventory.total_discovered_files == 0
    assert "does not exist" in report.known_facts[0].lower()


def test_empty_directory(tmp_path: Path) -> None:
    """Inspector should handle an empty directory with zero files."""
    empty_dir = tmp_path / "empty_dataset"
    empty_dir.mkdir()

    inspector = DatasetInspector(dataset_dir=empty_dir)
    report = inspector.inspect()

    assert report.dataset_exists
    assert report.is_directory
    assert report.inventory.total_discovered_files == 0
    assert report.inventory.total_json_files == 0
    assert report.parsing_sample.files_inspected == 0


def test_valid_json_and_schema_detection(tmp_path: Path) -> None:
    """Verify modern Cricsheet JSON match schema is correctly recognized."""
    match_dir = tmp_path / "matches"
    match_dir.mkdir()

    match_data = {
        "meta": {"data_version": "1.1.0", "created": "2024-01-01"},
        "info": {
            "match_type": "T20",
            "gender": "male",
            "teams": ["India", "Australia"],
            "venue": "Eden Gardens",
            "players": {"India": ["Player A"], "Australia": ["Player B"]},
            "outcome": {"winner": "India"},
        },
        "innings": [
            {
                "team": "India",
                "overs": [
                    {
                        "over": 0,
                        "deliveries": [{"batter": "Player A", "bowler": "Player B", "runs": {"batter": 4, "total": 4}}],
                    }
                ],
            }
        ],
    }

    (match_dir / "1001.json").write_text(json.dumps(match_data), encoding="utf-8")

    inspector = DatasetInspector(dataset_dir=match_dir, sample_size=10)
    report = inspector.inspect()

    assert report.inventory.total_json_files == 1
    assert report.parsing_sample.files_inspected == 1
    assert report.parsing_sample.successfully_parsed == 1
    assert report.parsing_sample.schema_family_counts.get("cricsheet_modern_overs") == 1
    assert report.parsing_sample.observed_match_types.get("T20") == 1
    assert report.parsing_sample.observed_genders.get("male") == 1
    assert "India" in report.parsing_sample.sample_teams
    assert "Australia" in report.parsing_sample.sample_teams
    assert report.parsing_sample.files_with_overs_format == 1
    assert report.parsing_sample.files_with_innings == 1
    assert report.parsing_sample.files_with_player_registries == 1
    assert report.parsing_sample.files_with_outcome_data == 1


def test_malformed_and_empty_json_files(tmp_path: Path) -> None:
    """Inspector must isolate corrupt/empty JSON files without halting execution."""
    data_dir = tmp_path / "mixed_files"
    data_dir.mkdir()

    # 1. Valid JSON
    (data_dir / "valid.json").write_text(json.dumps({"info": {"match_type": "ODI"}}), encoding="utf-8")
    # 2. Corrupt / Malformed JSON
    (data_dir / "corrupted.json").write_text("{ unquoted_key: 123, invalid_json ...", encoding="utf-8")
    # 3. 0-byte Empty file
    (data_dir / "empty.json").write_text("", encoding="utf-8")
    # 4. Non-JSON file
    (data_dir / "notes.txt").write_text("dataset documentation", encoding="utf-8")

    inspector = DatasetInspector(dataset_dir=data_dir, sample_size=10)
    report = inspector.inspect()

    assert report.inventory.total_discovered_files == 4
    assert report.inventory.total_json_files == 3
    assert report.inventory.non_json_files == 1
    assert report.inventory.empty_files_count == 1
    assert report.parsing_sample.files_inspected == 3
    assert report.parsing_sample.successfully_parsed == 1
    assert report.parsing_sample.malformed_json_count == 1
    assert report.parsing_sample.empty_json_count == 1
    assert len(report.parsing_sample.parsing_errors) == 1
    assert "corrupted.json" in report.parsing_sample.parsing_errors[0]["file"]


def test_different_top_level_structures_and_schema_variations(tmp_path: Path) -> None:
    """Test handling of list-based JSON, legacy deliveries format, and generic objects."""
    data_dir = tmp_path / "variations"
    data_dir.mkdir()

    # 1. List at top-level
    (data_dir / "list_data.json").write_text(json.dumps([{"id": 1}, {"id": 2}]), encoding="utf-8")

    # 2. Legacy Cricsheet deliveries format (flat deliveries list in innings)
    legacy_data = {
        "info": {"match_type": "Test"},
        "innings": [
            {
                "team": "England",
                "deliveries": [{"0.1": {"batsman": "Root", "bowler": "Cummins"}}],
            }
        ],
    }
    (data_dir / "legacy.json").write_text(json.dumps(legacy_data), encoding="utf-8")

    # 3. Generic dict
    (data_dir / "generic.json").write_text(json.dumps({"arbitrary_key": "arbitrary_val"}), encoding="utf-8")

    inspector = DatasetInspector(dataset_dir=data_dir, sample_size=10)
    report = inspector.inspect()

    assert report.parsing_sample.files_inspected == 3
    assert report.parsing_sample.successfully_parsed == 3
    assert report.parsing_sample.top_level_types.get("list") == 1
    assert report.parsing_sample.top_level_types.get("dict") == 2
    assert report.parsing_sample.schema_family_counts.get("non_dict_list") == 1
    assert report.parsing_sample.schema_family_counts.get("cricsheet_legacy_deliveries") == 1
    assert report.parsing_sample.schema_family_counts.get("generic_json_dict") == 1


def test_sample_size_handling(tmp_path: Path) -> None:
    """Verify deterministic sampling and inventory-only (sample_size=0) modes."""
    data_dir = tmp_path / "sample_test"
    data_dir.mkdir()

    for i in range(20):
        (data_dir / f"match_{i:02d}.json").write_text(
            json.dumps({"match_id": i}), encoding="utf-8"
        )

    # Test sample_size = 5 (subset)
    insp_5 = DatasetInspector(dataset_dir=data_dir, sample_size=5)
    rep_5 = insp_5.inspect()
    assert rep_5.inventory.total_json_files == 20
    assert rep_5.parsing_sample.files_inspected == 5

    # Test sample_size = 0 (inventory only)
    insp_0 = DatasetInspector(dataset_dir=data_dir, sample_size=0)
    rep_0 = insp_0.inspect()
    assert rep_0.inventory.total_json_files == 20
    assert rep_0.parsing_sample.files_inspected == 0
    assert rep_0.parsing_sample.successfully_parsed == 0

    # Test sample_size > total
    insp_50 = DatasetInspector(dataset_dir=data_dir, sample_size=50)
    rep_50 = insp_50.inspect()
    assert rep_50.parsing_sample.files_inspected == 20


def test_duplicate_file_detection(tmp_path: Path) -> None:
    """Verify size and hash based duplicate identification."""
    data_dir = tmp_path / "dups"
    data_dir.mkdir()

    content_a = json.dumps({"match": "identical_content_a", "score": 250})
    content_b = json.dumps({"match": "unique_content_b"})

    (data_dir / "file1.json").write_text(content_a, encoding="utf-8")
    (data_dir / "file1_copy.json").write_text(content_a, encoding="utf-8")
    (data_dir / "file2.json").write_text(content_b, encoding="utf-8")

    inspector = DatasetInspector(dataset_dir=data_dir, sample_size=10)
    report = inspector.inspect(compute_duplicates=True)

    assert report.inventory.total_json_files == 3
    assert report.inventory.confirmed_duplicate_hash_groups == 1
    assert report.inventory.confirmed_duplicate_files_count == 2


def test_report_json_export_and_console_rendering(tmp_path: Path) -> None:
    """Verify report serialization, file saving, and console summary output."""
    data_dir = tmp_path / "report_test"
    data_dir.mkdir()
    (data_dir / "sample.json").write_text(json.dumps({"info": {"match_type": "ODI"}}), encoding="utf-8")

    report_path = tmp_path / "reports" / "inspection.json"
    report = inspect_directory(directory=data_dir, sample_size=5, output_path=report_path)

    assert report_path.is_file()
    saved_data = json.loads(report_path.read_text(encoding="utf-8"))
    assert saved_data["dataset_root"] == str(data_dir.resolve())
    assert saved_data["inventory"]["total_json_files"] == 1

    console_str = report.render_console_summary()
    assert "CRICKET DATASET INSPECTION REPORT" in console_str
    assert "FILE INVENTORY" in console_str
    assert "SAMPLE SCHEMA INSPECTION" in console_str
