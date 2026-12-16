"""Dataset sources: which raw folder is which competition, and how to load them.

Folder order matters. When the same Cricsheet match id appears in more than
one folder, the first folder wins, so modern-layout folders (which also record
secondary dismissals) are read before the legacy one.

``T20I`` holds Cricsheet's full men's T20I archive (``t20s_male_csv2.zip``,
modern layout). ``T20_MENS_WORLDCUP`` and ``T20_MENS`` (legacy layout) are the
older download layout; they are still read if present, and any match already
loaded from ``T20I`` is skipped as a duplicate.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, Iterator, List, Optional

from src.ingestion.cricsheet_reader import (
    CricsheetFormatError,
    MatchRecord,
    read_legacy_info,
    read_legacy_match,
    read_modern_match,
)

FOCUS_TEAM = "India"
_MATCH_FILE = re.compile(r"^\d+\.csv$")


@dataclass(frozen=True)
class Source:
    """One raw dataset folder.

    Attributes:
        folder: Folder name under ``data/raw``.
        competition: Competition code stored in the database.
        layout: ``"modern"`` or ``"legacy"`` Cricsheet CSV layout.
        require_team: If set, only matches involving this team are kept.
    """

    folder: str
    competition: str
    layout: str
    require_team: Optional[str] = None


SOURCES: List[Source] = [
    Source("IPL", "IPL", "modern"),
    Source("SMAT", "SMAT", "modern"),
    Source("T20I", "T20I", "modern", require_team=FOCUS_TEAM),
    Source("T20_MENS_WORLDCUP", "T20I", "modern", require_team=FOCUS_TEAM),
    Source("T20_MENS", "T20I", "legacy", require_team=FOCUS_TEAM),
]

COMPETITION_NAMES: Dict[str, str] = {
    "IPL": "Indian Premier League",
    "SMAT": "Syed Mushtaq Ali Trophy",
    "T20I": "India Men's T20 Internationals",
}


@dataclass
class LoadReport:
    """What happened while loading the raw folders."""

    loaded: Dict[str, int] = field(default_factory=dict)
    skipped_duplicate: Dict[str, int] = field(default_factory=dict)
    skipped_filtered: Dict[str, int] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def bump(self, bucket: Dict[str, int], folder: str) -> None:
        bucket[folder] = bucket.get(folder, 0) + 1


@dataclass
class LoadedMatch:
    competition: str
    folder: str
    record: MatchRecord


def match_files(folder: Path) -> List[Path]:
    """Per-match delivery files in a folder, sorted by match id.

    Skips ``*_info.csv``, ``all_matches.csv``, README/LICENSE and anything else.
    """
    if not folder.is_dir():
        return []
    files = [p for p in folder.iterdir() if p.is_file() and _MATCH_FILE.match(p.name)]
    return sorted(files, key=lambda p: int(p.stem))


def _involves(teams: List[str], team: Optional[str]) -> bool:
    return team is None or team in teams


def iter_matches(raw_dir: Path,
                 sources: List[Source] = SOURCES,
                 report: Optional[LoadReport] = None,
                 progress: Optional[Callable[[str, int, int], None]] = None
                 ) -> Iterator[LoadedMatch]:
    """Yield every usable match from the raw folders, deduplicated by match id.

    Unreadable files are recorded in ``report.errors`` and skipped rather than
    stopping the whole load.
    """
    report = report if report is not None else LoadReport()
    seen: set[str] = set()

    for source in sources:
        files = match_files(Path(raw_dir) / source.folder)
        for index, path in enumerate(files, start=1):
            if progress:
                progress(source.folder, index, len(files))
            match_id = path.stem
            if match_id in seen:
                report.bump(report.skipped_duplicate, source.folder)
                continue
            try:
                if source.layout == "legacy":
                    # Cheap header read first: most T20Is don't involve India.
                    _, teams = read_legacy_info(path)
                    if not _involves(teams, source.require_team):
                        report.bump(report.skipped_filtered, source.folder)
                        continue
                    record = read_legacy_match(path)
                else:
                    record = read_modern_match(path)
                    if not _involves(record.teams, source.require_team):
                        report.bump(report.skipped_filtered, source.folder)
                        continue
            except (CricsheetFormatError, OSError, ValueError, KeyError) as exc:
                report.errors.append(f"{source.folder}/{path.name}: {exc}")
                continue

            seen.add(match_id)
            report.bump(report.loaded, source.folder)
            for w in record.warnings:
                report.warnings.append(f"{source.folder}/{path.name}: {w}")
            yield LoadedMatch(source.competition, source.folder, record)
