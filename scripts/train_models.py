"""Train the performance-prediction models and write an evaluation report.

Usage (from the project root, after building the database):
    python scripts/train_models.py
"""

from __future__ import annotations

import json
import sqlite3
import sys
from contextlib import closing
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
    s = m.get("season", {})
    return (f"    {name:<10} MAE {m.get('innings_mae', '-'):>7}  RMSE {m.get('innings_rmse', '-'):>7}  "
            f"bias {m.get('bias', '-'):>7}  pre-season MAE {s.get('pre_season_mae', '-'):>7} "
            f"rank {s.get('pre_season_spearman', '-'):>6}  (in-season MAE {s.get('mae', '-'):>7})")


def train(db_path: Path = DB_PATH, model_path: Path = MODEL_PATH,
          report_path: Path = REPORT_PATH):
    """Train on ``db_path``, save the bundle to ``model_path`` and the evaluation
    to ``report_path``, print the summary, and return the bundle."""
    start = time.time()
    with closing(sqlite3.connect(db_path)) as conn:
        bundle = models.train_all(conn)
        # best-position experiment: evaluated on held-out players, reported only
        bundle.metrics["best_position"] = position_model.train(
            position_model.load_batting(conn)).metrics
    model_path.parent.mkdir(parents=True, exist_ok=True)
    models.save(bundle, model_path)

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(bundle.metrics, indent=2), encoding="utf-8")

    proto = bundle.metrics["protocol"]
    print(f"Trained in {time.time() - start:.0f}s. Rolling-origin evaluation, test seasons "
          f"{proto['test_seasons'][0]}-{proto['test_seasons'][-1]} "
          f"(players with {proto['min_previous_innings']}+ prior innings), pooled:\n")
    for target, block in bundle.metrics["targets"].items():
        print(f"  {target}  ({block['pooled']['model']['n']} test innings)")
        for name, m in block["pooled"].items():
            print(_line(name, m))
        d = block["decision"]
        print(f"    -> dashboard uses: {d['used']}  ({d['metric']}: model {d['model_error']}"
              f" v last-10 {d['last10_error']})")
        iv = block.get("intervals")
        if iv:
            for k in ("model", "last10"):
                if k in iv:
                    print(f"    80% range [{k}]: coverage {iv[k]['coverage']:.1%}, "
                          f"mean width {iv[k]['mean_width']}")
            print(f"    range shown on dashboard: {iv['shipped']}")
        print()
    pos = bundle.metrics["best_position"]
    print(f"\n  best_position experiment ({pos['players_with_2plus_positions']} held-out players)")
    print(f"    model picks actual best position:    {pos['top1_accuracy_model']:.1%}")
    print(f"    'most-used position' baseline:       {pos['top1_accuracy_most_used_position']:.1%}")
    print(f"    random choice:                       {pos['top1_accuracy_random']:.1%}")
    print(f"\nModel saved to {model_path}\nReport saved to {report_path}")
    return bundle


def main() -> int:
    if not DB_PATH.is_file():
        print("Build the database first: python scripts/build_database.py")
        return 1
    train()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
