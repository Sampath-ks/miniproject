"""Build data/processed/cricket.db from the raw Cricsheet folders.

Usage (from the project root):
    python scripts/build_database.py
    python scripts/build_database.py --data-dir data/raw --db data/processed/cricket.db
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.config import config  # noqa: E402
from src.database.build import build_database  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", type=Path, default=config.dataset_dir)
    parser.add_argument("--db", type=Path, default=config.processed_dir / "cricket.db")
    args = parser.parse_args()

    def progress(folder: str, i: int, n: int) -> None:
        if i == 1 or i % 500 == 0 or i == n:
            print(f"  reading {folder}: {i}/{n}", flush=True)

    start = time.time()
    result = build_database(args.data_dir, args.db, progress=progress)

    print(f"\nDatabase written to {result.db_path} in {time.time() - start:.0f}s")
    for table, n in result.table_counts.items():
        print(f"  {table:<20}{n:>10,}")
    if result.load_report.errors:
        print(f"\n{len(result.load_report.errors)} files skipped:")
        for e in result.load_report.errors[:10]:
            print("  ", e)
    if result.players_needing_review:
        print("\nPlayers without a Cricsheet id (needs_review = 1):",
              ", ".join(result.players_needing_review))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
