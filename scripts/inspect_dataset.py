#!/usr/bin/env python
"""Command-line script to inspect a cricket match JSON dataset directory.

Usage examples:
    python scripts/inspect_dataset.py --data-dir "path/to/json/folder" --sample-size 100
    python scripts/inspect_dataset.py --output reports/latest_inspection.json
    python scripts/inspect_dataset.py --inventory-only
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Ensure project root is in sys.path when running script directly
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import config  # noqa: E402
from src.ingestion.inspect_dataset import DatasetInspector  # noqa: E402


def parse_arguments() -> argparse.Namespace:
    """Parse and validate command line arguments."""
    parser = argparse.ArgumentParser(
        description="Inspect Cricket JSON Dataset (Phase 1 Inspection Tool)",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--data-dir",
        type=str,
        default=None,
        help="Path to directory containing cricket JSON files (defaults to CRICKET_DATA_DIR)",
    )
    parser.add_argument(
        "--sample-size",
        type=int,
        default=None,
        help="Number of files to sample for detailed schema inspection",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=str,
        default=None,
        help="Path where machine-readable JSON report should be saved",
    )
    parser.add_argument(
        "--inventory-only",
        action="store_true",
        help="Scan filesystem inventory only without parsing JSON contents",
    )
    parser.add_argument(
        "--no-duplicates",
        action="store_true",
        help="Skip duplicate file hash detection to speed up inspection",
    )
    return parser.parse_args()


def main() -> int:
    """Main CLI entrypoint."""
    args = parse_arguments()

    # Determine dataset directory
    if args.data_dir:
        target_dir = Path(args.data_dir)
        if not target_dir.is_absolute():
            target_dir = (PROJECT_ROOT / target_dir).resolve()
    else:
        target_dir = config.dataset_dir

    # Determine sample size
    if args.inventory_only:
        sample_size = 0
    elif args.sample_size is not None:
        if args.sample_size < 0:
            sys.stderr.write("Error: --sample-size must be a non-negative integer.\n")
            return 2
        sample_size = args.sample_size
    else:
        sample_size = config.default_sample_size

    # Validate target directory existence
    if not target_dir.exists():
        sys.stderr.write(
            f"Error: Target dataset directory does not exist: {target_dir}\n"
            f"Please verify the path, configure CRICKET_DATA_DIR in your environment or .env file,\n"
            f"or pass --data-dir explicitly.\n"
        )
        return 1

    if not target_dir.is_dir():
        sys.stderr.write(
            f"Error: Target path exists but is not a directory: {target_dir}\n"
        )
        return 1

    print(f"Starting inspection on dataset directory:\n  {target_dir}")
    print(f"Sampling configuration: up to {sample_size} file(s)")
    if args.inventory_only:
        print("Mode: Inventory scanning only (skipping schema parsing)")

    # Execute inspection
    inspector = DatasetInspector(dataset_dir=target_dir, sample_size=sample_size)
    report = inspector.inspect(compute_duplicates=not args.no_duplicates)

    # Determine output report path
    output_path = None
    if args.output:
        output_path = Path(args.output)
        if not output_path.is_absolute():
            output_path = (PROJECT_ROOT / output_path).resolve()
    else:
        # Default report path inside reports/
        config.ensure_directories()
        output_path = config.reports_dir / "latest_inspection.json"

    saved_path = report.save_json(output_path)

    # Print summary to console
    print()
    print(report.render_console_summary())
    print()
    print(f"Machine-readable JSON report successfully saved to:\n  {saved_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
