"""Dataset Inspection Utility for Cricket Match Data.

Provides non-destructive, safe filesystem inventory scanning, schema discovery,
and diagnostic reporting for collections of cricket match JSON files.
"""

from __future__ import annotations

import collections
import hashlib
import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Counter, Dict, List, Optional, Sequence, Set, Tuple

logger = logging.getLogger(__name__)


def human_readable_bytes(num_bytes: int) -> str:
    """Format byte counts into human-readable strings (B, KB, MB, GB)."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    for unit in ["KB", "MB", "GB", "TB"]:
        num_bytes_float = num_bytes / 1024.0
        if num_bytes_float < 1024.0 or unit == "TB":
            return f"{num_bytes_float:.2f} {unit}"
        num_bytes = int(num_bytes_float)
    return f"{num_bytes} B"


def compute_fast_hash(file_path: Path, max_bytes: int = 8192) -> Optional[str]:
    """Compute a fast hash using the file size and leading/trailing bytes.

    This avoids reading multi-megabyte files entirely when detecting duplicates,
    while still providing high reliability for identifying identical contents.
    """
    try:
        size = file_path.stat().st_size
        hasher = hashlib.sha256()
        hasher.update(size.to_bytes(8, byteorder="big"))

        with file_path.open("rb") as f:
            if size <= max_bytes * 2:
                hasher.update(f.read())
            else:
                hasher.update(f.read(max_bytes))
                f.seek(max(0, size - max_bytes))
                hasher.update(f.read(max_bytes))
        return hasher.hexdigest()
    except OSError as err:
        logger.debug("Failed to hash %s: %s", file_path, err)
        return None


@dataclass
class FileInventory:
    """Summary of raw filesystem files discovered in the dataset root."""

    total_discovered_files: int = 0
    total_json_files: int = 0
    non_json_files: int = 0
    extension_counts: Dict[str, int] = field(default_factory=dict)
    total_size_bytes: int = 0
    min_size_bytes: int = 0
    max_size_bytes: int = 0
    avg_size_bytes: float = 0.0
    empty_files_count: int = 0
    sample_discovered_paths: List[str] = field(default_factory=list)
    possible_duplicate_size_groups: int = 0
    possible_duplicate_candidate_files: int = 0
    confirmed_duplicate_hash_groups: int = 0
    confirmed_duplicate_files_count: int = 0


@dataclass
class ParsingSummary:
    """Results from parsing a sample of JSON files for schema exploration."""

    sample_requested: int = 0
    files_inspected: int = 0
    successfully_parsed: int = 0
    malformed_json_count: int = 0
    unreadable_files_count: int = 0
    empty_json_count: int = 0
    parsing_errors: List[Dict[str, str]] = field(default_factory=list)

    # Schema & structure distributions
    top_level_types: Dict[str, int] = field(default_factory=dict)
    top_level_key_frequencies: Dict[str, int] = field(default_factory=dict)
    schema_family_counts: Dict[str, int] = field(default_factory=dict)

    # Observed cricket domain fields across parsed sample
    observed_match_types: Dict[str, int] = field(default_factory=dict)
    observed_genders: Dict[str, int] = field(default_factory=dict)
    sample_teams: List[str] = field(default_factory=list)
    sample_venues: List[str] = field(default_factory=list)
    files_with_innings: int = 0
    files_with_overs_format: int = 0
    files_with_legacy_deliveries_format: int = 0
    files_with_player_registries: int = 0
    files_with_outcome_data: int = 0
    data_versions_observed: Dict[str, int] = field(default_factory=dict)


@dataclass
class InspectionReport:
    """Comprehensive inspection report combining inventory, sampling, and diagnostics."""

    inspection_timestamp: str
    dataset_root: str
    dataset_exists: bool
    is_directory: bool
    inventory: FileInventory
    parsing_sample: ParsingSummary
    known_facts: List[str] = field(default_factory=list)
    unknowns_and_limitations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert report to standard serializable dictionary."""
        return asdict(self)

    def save_json(self, output_path: Path) -> Path:
        """Save report to a JSON file, creating parent directories if needed."""
        target = output_path.resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)
        return target

    def render_console_summary(self) -> str:
        """Render a clean, human-readable terminal summary."""
        lines: List[str] = [
            "=" * 72,
            "CRICKET DATASET INSPECTION REPORT (PHASE 1)",
            "=" * 72,
            f"Timestamp     : {self.inspection_timestamp}",
            f"Dataset Root  : {self.dataset_root}",
            f"Status        : {'Directory Found' if self.dataset_exists else 'NOT FOUND / INACCESSIBLE'}",
            "-" * 72,
            "FILE INVENTORY:",
            f"  Total Files Discovered : {self.inventory.total_discovered_files}",
            f"  JSON Files Discovered  : {self.inventory.total_json_files}",
            f"  Non-JSON Files         : {self.inventory.non_json_files}",
            f"  Empty Files (0 bytes)  : {self.inventory.empty_files_count}",
            f"  Total JSON Size        : {human_readable_bytes(self.inventory.total_size_bytes)}",
        ]

        if self.inventory.total_json_files > 0:
            lines.extend([
                f"  Min File Size          : {human_readable_bytes(self.inventory.min_size_bytes)}",
                f"  Max File Size          : {human_readable_bytes(self.inventory.max_size_bytes)}",
                f"  Avg File Size          : {human_readable_bytes(int(self.inventory.avg_size_bytes))}",
                f"  Possible Duplicates    : {self.inventory.confirmed_duplicate_files_count} file(s) in "
                f"{self.inventory.confirmed_duplicate_hash_groups} duplicate group(s)",
            ])

        lines.extend([
            "-" * 72,
            "SAMPLE SCHEMA INSPECTION:",
            f"  Sample Requested       : {self.parsing_sample.sample_requested}",
            f"  Files Inspected        : {self.parsing_sample.files_inspected}",
            f"  Successfully Parsed    : {self.parsing_sample.successfully_parsed}",
            f"  Malformed / Corrupted  : {self.parsing_sample.malformed_json_count}",
            f"  Empty Files            : {self.parsing_sample.empty_json_count}",
            f"  Unreadable (I/O error) : {self.parsing_sample.unreadable_files_count}",
        ])

        if self.parsing_sample.top_level_types:
            top_types = ", ".join(f"{k}: {v}" for k, v in self.parsing_sample.top_level_types.items())
            lines.append(f"  Top-level Types        : {top_types}")

        if self.parsing_sample.schema_family_counts:
            lines.append("  Detected Schema Families:")
            for family, count in self.parsing_sample.schema_family_counts.items():
                lines.append(f"    - {family}: {count} file(s)")

        if self.parsing_sample.observed_match_types:
            match_types = ", ".join(
                f"{k}: {v}" for k, v in sorted(self.parsing_sample.observed_match_types.items())
            )
            lines.append(f"  Match Types Observed   : {match_types}")

        if self.parsing_sample.sample_teams:
            sample_teams_str = ", ".join(self.parsing_sample.sample_teams[:8])
            if len(self.parsing_sample.sample_teams) > 8:
                sample_teams_str += f" ... (+{len(self.parsing_sample.sample_teams) - 8} more)"
            lines.append(f"  Sample Teams           : {sample_teams_str}")

        lines.extend([
            "-" * 72,
            "SUMMARY OF KNOWN FACTS:",
        ])
        for fact in self.known_facts:
            lines.append(f"  * {fact}")

        lines.extend([
            "-" * 72,
            "UNKNOWNS & LIMITATIONS:",
        ])
        for unk in self.unknowns_and_limitations:
            lines.append(f"  ! {unk}")

        lines.append("=" * 72)
        return "\n".join(lines)


class DatasetInspector:
    """Inspector engine that discovers, samples, and profiles cricket JSON data."""

    def __init__(self, dataset_dir: Path, sample_size: int = 50) -> None:
        self.dataset_dir = dataset_dir.resolve()
        self.sample_size = max(0, sample_size)

    def discover_files(self) -> Tuple[List[Path], Dict[str, int], int]:
        """Discover all files recursively, separating JSON from non-JSON files.

        Returns:
            Tuple of:
            - Sorted list of JSON file paths
            - Dictionary of extension counts
            - Count of non-JSON files
        """
        if not self.dataset_dir.is_dir():
            return [], {}, 0

        json_paths: List[Path] = []
        ext_counter: Counter[str] = collections.Counter()
        non_json_count = 0

        # Scan directory tree safely
        try:
            for item in self.dataset_dir.rglob("*"):
                if item.is_file():
                    ext = item.suffix.lower()
                    ext_key = ext if ext else "<no_extension>"
                    ext_counter[ext_key] += 1
                    if ext == ".json":
                        json_paths.append(item)
                    else:
                        non_json_count += 1
        except OSError as err:
            logger.error("Error traversing directory %s: %s", self.dataset_dir, err)

        # Sort for deterministic processing
        json_paths.sort()
        return json_paths, dict(ext_counter), non_json_count

    def compute_duplicate_inventory(
        self, files: Sequence[Path]
    ) -> Tuple[int, int, int, int]:
        """Efficiently detect potential duplicate files using size grouping then fast hash.

        Returns:
            Tuple of:
            - Number of size-collision groups
            - Number of candidate files sharing a size
            - Number of confirmed duplicate hash groups
            - Number of confirmed duplicate files
        """
        size_groups: Dict[int, List[Path]] = collections.defaultdict(list)
        for p in files:
            try:
                sz = p.stat().st_size
                size_groups[sz].append(p)
            except OSError:
                continue

        duplicate_size_groups = 0
        candidate_count = 0
        hash_groups: Dict[str, List[Path]] = collections.defaultdict(list)

        for sz, group in size_groups.items():
            if len(group) > 1:
                duplicate_size_groups += 1
                candidate_count += len(group)
                # Compute fast hash for colliding size group
                for fpath in group:
                    h = compute_fast_hash(fpath)
                    if h:
                        hash_groups[h].append(fpath)

        confirmed_hash_groups = 0
        confirmed_duplicate_files = 0
        for h, group in hash_groups.items():
            if len(group) > 1:
                confirmed_hash_groups += 1
                confirmed_duplicate_files += len(group)

        return (
            duplicate_size_groups,
            candidate_count,
            confirmed_hash_groups,
            confirmed_duplicate_files,
        )

    def select_sample(self, sorted_files: Sequence[Path]) -> List[Path]:
        """Deterministically select a representative sample of files.

        Uses evenly spaced strides across the sorted file list to ensure uniform
        representation across whatever ordering is present in the collection.
        """
        total = len(sorted_files)
        if total == 0 or self.sample_size == 0:
            return []
        if self.sample_size >= total:
            return list(sorted_files)

        # Evenly spaced sampling
        step = total / self.sample_size
        indices = [int(i * step) for i in range(self.sample_size)]
        # Ensure unique indices
        unique_indices = sorted(set(indices))
        return [sorted_files[idx] for idx in unique_indices]

    def inspect_file_schema(self, file_path: Path) -> Dict[str, Any]:
        """Inspect a single JSON file safely and extract structural observations."""
        try:
            stat = file_path.stat()
            file_size = stat.st_size
        except OSError as err:
            return {"status": "unreadable", "error": str(err), "file": str(file_path)}

        if file_size == 0:
            return {
                "status": "empty",
                "error": "File is 0 bytes",
                "file": str(file_path),
            }

        try:
            with file_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as jde:
            # Try utf-8-sig in case of BOM
            try:
                with file_path.open("r", encoding="utf-8-sig") as f:
                    data = json.load(f)
            except Exception:
                return {
                    "status": "malformed_json",
                    "error": f"JSONDecodeError at line {jde.lineno}, col {jde.colno}: {jde.msg}",
                    "file": str(file_path),
                }
        except (UnicodeDecodeError, OSError) as err:
            return {
                "status": "unreadable",
                "error": f"{type(err).__name__}: {err}",
                "file": str(file_path),
            }

        # Analyze structure
        top_level_type = type(data).__name__
        result: Dict[str, Any] = {
            "status": "success",
            "file": str(file_path),
            "top_level_type": top_level_type,
            "top_level_keys": list(data.keys()) if isinstance(data, dict) else [],
            "schema_family": "unknown",
            "match_type": None,
            "gender": None,
            "teams": [],
            "venue": None,
            "has_innings": False,
            "has_overs_format": False,
            "has_legacy_deliveries_format": False,
            "has_player_registry": False,
            "has_outcome": False,
            "data_version": None,
        }

        if not isinstance(data, dict):
            result["schema_family"] = f"non_dict_{top_level_type}"
            return result

        # Check for Cricsheet metadata & versioning
        meta = data.get("meta")
        if isinstance(meta, dict):
            result["data_version"] = meta.get("data_version")

        info = data.get("info")
        if isinstance(info, dict):
            result["match_type"] = info.get("match_type")
            result["gender"] = info.get("gender")
            if isinstance(info.get("teams"), list):
                result["teams"] = [str(t) for t in info["teams"]]
            if "venue" in info:
                result["venue"] = str(info["venue"])
            if isinstance(info.get("players"), dict):
                result["has_player_registry"] = True
            if "outcome" in info:
                result["has_outcome"] = True

        # Check innings structure
        innings = data.get("innings")
        if isinstance(innings, list):
            result["has_innings"] = True
            for inn in innings:
                if isinstance(inn, dict):
                    if "overs" in inn:
                        result["has_overs_format"] = True
                    if "deliveries" in inn:
                        result["has_legacy_deliveries_format"] = True

        # Categorize schema family
        if "info" in data and "innings" in data:
            if result["has_overs_format"]:
                result["schema_family"] = "cricsheet_modern_overs"
            elif result["has_legacy_deliveries_format"]:
                result["schema_family"] = "cricsheet_legacy_deliveries"
            else:
                result["schema_family"] = "cricsheet_innings_other"
        elif "match_details" in data or "matchDetails" in data:
            result["schema_family"] = "espncricinfo_match"
        else:
            result["schema_family"] = "generic_json_dict"

        return result

    def inspect(self, compute_duplicates: bool = True) -> InspectionReport:
        """Execute full dataset discovery, inventory calculation, and sample inspection."""
        now_utc = datetime.now(timezone.utc).isoformat()

        if not self.dataset_dir.exists():
            return InspectionReport(
                inspection_timestamp=now_utc,
                dataset_root=str(self.dataset_dir),
                dataset_exists=False,
                is_directory=False,
                inventory=FileInventory(),
                parsing_sample=ParsingSummary(),
                known_facts=["Dataset path does not exist on filesystem."],
                unknowns_and_limitations=[
                    "Cannot discover files or infer schema until valid path is configured."
                ],
            )

        if not self.dataset_dir.is_dir():
            return InspectionReport(
                inspection_timestamp=now_utc,
                dataset_root=str(self.dataset_dir),
                dataset_exists=True,
                is_directory=False,
                inventory=FileInventory(),
                parsing_sample=ParsingSummary(),
                known_facts=["Target path exists but is a file, not a directory."],
                unknowns_and_limitations=["Inspection requires a directory root."],
            )

        # 1. Discover files
        json_files, ext_counts, non_json_count = self.discover_files()
        total_discovered = len(json_files) + non_json_count

        # 2. File size inventory
        total_size = 0
        min_size = 0
        max_size = 0
        empty_count = 0
        sizes: List[int] = []

        for p in json_files:
            try:
                sz = p.stat().st_size
                sizes.append(sz)
                total_size += sz
                if sz == 0:
                    empty_count += 1
            except OSError:
                continue

        if sizes:
            min_size = min(sizes)
            max_size = max(sizes)
            avg_size = total_size / len(sizes)
        else:
            avg_size = 0.0

        # Relative sample paths for inventory display
        sample_paths: List[str] = []
        for p in json_files[:5]:
            try:
                sample_paths.append(str(p.relative_to(self.dataset_dir)))
            except ValueError:
                sample_paths.append(p.name)

        # 3. Duplicate detection
        dup_size_groups, cand_files, dup_hash_groups, dup_files = (0, 0, 0, 0)
        if compute_duplicates and json_files:
            (
                dup_size_groups,
                cand_files,
                dup_hash_groups,
                dup_files,
            ) = self.compute_duplicate_inventory(json_files)

        inventory = FileInventory(
            total_discovered_files=total_discovered,
            total_json_files=len(json_files),
            non_json_files=non_json_count,
            extension_counts=ext_counts,
            total_size_bytes=total_size,
            min_size_bytes=min_size,
            max_size_bytes=max_size,
            avg_size_bytes=avg_size,
            empty_files_count=empty_count,
            sample_discovered_paths=sample_paths,
            possible_duplicate_size_groups=dup_size_groups,
            possible_duplicate_candidate_files=cand_files,
            confirmed_duplicate_hash_groups=dup_hash_groups,
            confirmed_duplicate_files_count=dup_files,
        )

        # 4. Sample parsing for schema discovery
        sample_files = self.select_sample(json_files)
        parsing_summary = ParsingSummary(
            sample_requested=self.sample_size,
            files_inspected=len(sample_files),
        )

        top_level_types_counter: Counter[str] = collections.Counter()
        top_keys_counter: Counter[str] = collections.Counter()
        schema_counter: Counter[str] = collections.Counter()
        match_types_counter: Counter[str] = collections.Counter()
        gender_counter: Counter[str] = collections.Counter()
        version_counter: Counter[str] = collections.Counter()
        observed_teams: Set[str] = set()
        observed_venues: Set[str] = set()

        for fpath in sample_files:
            file_res = self.inspect_file_schema(fpath)
            st = file_res.get("status")

            if st == "success":
                parsing_summary.successfully_parsed += 1
                top_level_types_counter[file_res["top_level_type"]] += 1
                schema_counter[file_res["schema_family"]] += 1

                for k in file_res.get("top_level_keys", []):
                    top_keys_counter[k] += 1

                if file_res.get("match_type"):
                    match_types_counter[str(file_res["match_type"])] += 1
                if file_res.get("gender"):
                    gender_counter[str(file_res["gender"])] += 1
                if file_res.get("data_version"):
                    version_counter[str(file_res["data_version"])] += 1

                for tm in file_res.get("teams", []):
                    observed_teams.add(tm)
                if file_res.get("venue"):
                    observed_venues.add(str(file_res["venue"]))

                if file_res.get("has_innings"):
                    parsing_summary.files_with_innings += 1
                if file_res.get("has_overs_format"):
                    parsing_summary.files_with_overs_format += 1
                if file_res.get("has_legacy_deliveries_format"):
                    parsing_summary.files_with_legacy_deliveries_format += 1
                if file_res.get("has_player_registry"):
                    parsing_summary.files_with_player_registries += 1
                if file_res.get("has_outcome"):
                    parsing_summary.files_with_outcome_data += 1

            elif st == "empty":
                parsing_summary.empty_json_count += 1
            elif st == "malformed_json":
                parsing_summary.malformed_json_count += 1
                parsing_summary.parsing_errors.append(
                    {"file": file_res["file"], "error": file_res.get("error", "")}
                )
            elif st == "unreadable":
                parsing_summary.unreadable_files_count += 1
                parsing_summary.parsing_errors.append(
                    {"file": file_res["file"], "error": file_res.get("error", "")}
                )

        parsing_summary.top_level_types = dict(top_level_types_counter)
        parsing_summary.top_level_key_frequencies = dict(top_keys_counter)
        parsing_summary.schema_family_counts = dict(schema_counter)
        parsing_summary.observed_match_types = dict(match_types_counter)
        parsing_summary.observed_genders = dict(gender_counter)
        parsing_summary.data_versions_observed = dict(version_counter)
        parsing_summary.sample_teams = sorted(observed_teams)
        parsing_summary.sample_venues = sorted(observed_venues)

        # 5. Formulate known facts and limitations
        known_facts: List[str] = [
            f"Directory exists with {inventory.total_json_files} JSON files across "
            f"{human_readable_bytes(inventory.total_size_bytes)} total storage.",
        ]

        if inventory.non_json_files > 0:
            known_facts.append(
                f"Contains {inventory.non_json_files} non-JSON file(s) (e.g. {inventory.extension_counts})."
            )

        if parsing_summary.successfully_parsed > 0:
            primary_schema = (
                schema_counter.most_common(1)[0][0] if schema_counter else "unknown"
            )
            known_facts.append(
                f"Sampled {parsing_summary.files_inspected} files: primary schema family is '{primary_schema}'."
            )
            if parsing_summary.observed_match_types:
                mtypes = ", ".join(parsing_summary.observed_match_types.keys())
                known_facts.append(f"Observed match format types in sample: {mtypes}.")
            if parsing_summary.files_with_innings > 0:
                known_facts.append(
                    f"{parsing_summary.files_with_innings}/{parsing_summary.successfully_parsed} parsed matches contain structured innings data."
                )

        limitations: List[str] = []
        if self.sample_size < len(json_files):
            limitations.append(
                f"Sample size ({self.sample_size}) is smaller than total discovered JSON files ({len(json_files)}); "
                "uninspected files may contain format edge cases or schema variations."
            )
        if inventory.empty_files_count > 0:
            limitations.append(
                f"Discovered {inventory.empty_files_count} zero-byte empty file(s)."
            )
        if parsing_summary.malformed_json_count > 0:
            limitations.append(
                f"Found {parsing_summary.malformed_json_count} malformed JSON file(s) that could not be parsed."
            )
        if inventory.confirmed_duplicate_files_count > 0:
            limitations.append(
                f"Detected {inventory.confirmed_duplicate_files_count} duplicate files based on content hash; deduplication will be required during ingestion."
            )
        if not limitations:
            limitations.append("All sampled files conformed to expected JSON syntax without errors.")

        return InspectionReport(
            inspection_timestamp=now_utc,
            dataset_root=str(self.dataset_dir),
            dataset_exists=True,
            is_directory=True,
            inventory=inventory,
            parsing_sample=parsing_summary,
            known_facts=known_facts,
            unknowns_and_limitations=limitations,
        )


def inspect_directory(
    directory: Path,
    sample_size: int = 50,
    output_path: Optional[Path] = None,
    compute_duplicates: bool = True,
) -> InspectionReport:
    """Convenience functional wrapper to inspect a directory and optionally write report.

    Args:
        directory: Root directory containing JSON files.
        sample_size: Number of files to sample for schema inspection.
        output_path: Optional path to save JSON report.
        compute_duplicates: Whether to compute size- and hash-based duplicate groups.

    Returns:
        InspectionReport instance.
    """
    inspector = DatasetInspector(dataset_dir=directory, sample_size=sample_size)
    report = inspector.inspect(compute_duplicates=compute_duplicates)
    if output_path is not None:
        report.save_json(output_path)
    return report
