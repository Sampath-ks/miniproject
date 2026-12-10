"""Read every raw match file, run quality checks, and write a load report.

Usage (from the project root):
    python scripts/load_raw.py
    python scripts/load_raw.py --data-dir data/raw --output reports/load_report.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.config import config  # noqa: E402
from src.ingestion.sources import LoadReport, iter_matches  # noqa: E402
from src.ingestion.validation import check_match  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", type=Path, default=config.dataset_dir)
    parser.add_argument("--output", type=Path, default=config.reports_dir / "load_report.json")
    args = parser.parse_args()

    report = LoadReport()
    deliveries = Counter()
    seasons: dict[str, set] = {}
    people: set[str] = set()
    issues: dict[str, list] = {}

    def progress(folder: str, i: int, n: int) -> None:
        if i == 1 or i % 250 == 0 or i == n:
            print(f"  {folder}: {i}/{n}", flush=True)

    for m in iter_matches(args.data_dir, report=report, progress=progress):
        rec = m.record
        deliveries[m.competition] += len(rec.deliveries)
        seasons.setdefault(m.competition, set()).add(rec.info.get("season", "?"))
        people.update(rec.registry.get(name) for _, name in rec.players if name in rec.registry)
        found = check_match(rec)
        if found:
            issues[f"{m.folder}/{rec.source_match_id}"] = found

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "data_dir": str(args.data_dir),
        "matches_loaded": report.loaded,
        "skipped_duplicate": report.skipped_duplicate,
        "skipped_not_involving_india": report.skipped_filtered,
        "deliveries_by_competition": dict(deliveries),
        "seasons_by_competition": {k: sorted(v) for k, v in seasons.items()},
        "unique_players": len(people),
        "read_errors": report.errors,
        "reader_warnings": report.warnings,
        "matches_with_issues": len(issues),
        "issue_counts": dict(Counter(re.sub(r"\d+", "N", i.split(":")[0])
                                     for v in issues.values() for i in v).most_common(15)),
        "issues": issues,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("\nMatches loaded:   ", report.loaded)
    print("Duplicates skipped:", report.skipped_duplicate)
    print("Non-India skipped: ", report.skipped_filtered)
    print("Deliveries:        ", dict(deliveries))
    print("Unique players:    ", len(people))
    print("Read errors:       ", len(report.errors))
    print("Matches w/ issues: ", len(issues))
    print(f"Report written to {args.output}")
    return 0 if not report.errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
