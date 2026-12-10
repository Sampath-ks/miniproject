"""Train the performance-prediction models and write an evaluation report.

Usage (from the project root, after building the database):
    python scripts/train_models.py
"""

from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.config import config  # noqa: E402
from src.machine_learning import models, position_model  # noqa: E402

DB_PATH = config.processed_dir / "cricket.db"
MODEL_PATH = config.processed_dir / "models" / "performance.joblib"
REPORT_PATH = config.reports_dir / "ml_report.json"


def _line(name: str, m: dict) -> str:
    s = m.get("season", m)
    return (f"    {name:<22} RMSE {m.get('innings_rmse', '-'):>7}  bias {m.get('bias', '-'):>7}  "
            f"season MAE {s.get('mae', '-'):>7}  season rank corr {s.get('spearman', '-'):>6}")


def main() -> int:
    if not DB_PATH.is_file():
        print("Build the database first: python scripts/build_database.py")
        return 1
    start = time.time()
    with sqlite3.connect(DB_PATH) as conn:
        bundle = models.train_all(conn)
        # best-position experiment: evaluated on held-out players, reported only
        bundle.metrics["best_position"] = position_model.train(
            position_model.load_batting(conn)).metrics
    models.save(bundle, MODEL_PATH)

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(bundle.metrics, indent=2), encoding="utf-8")

    split = bundle.metrics["split"]
    print(f"Trained in {time.time() - start:.0f}s. Evaluation: train <= {split['train_until']}, "
          f"test >= {split['test_from']} (players with {split['min_previous_innings']}+ prior innings)\n")
    for target in ("batting_runs", "batting_strike_rate", "bowling_wickets", "bowling_economy"):
        block = bundle.metrics[target]
        print(f"  {target}  ({block['test_innings']} test innings)")
        for name, m in block.items():
            if isinstance(m, dict):
                print(_line(name, m))
    pos = bundle.metrics["best_position"]
    print(f"\n  best_position experiment ({pos['players_with_2plus_positions']} held-out players)")
    print(f"    model picks actual best position:    {pos['top1_accuracy_model']:.1%}")
    print(f"    'most-used position' baseline:       {pos['top1_accuracy_most_used_position']:.1%}")
    print(f"    random choice:                       {pos['top1_accuracy_random']:.1%}")
    print(f"\nModel saved to {MODEL_PATH}\nReport saved to {REPORT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
