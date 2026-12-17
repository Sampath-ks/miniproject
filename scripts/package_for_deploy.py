"""Copy the built database (gzip-compressed) and trained model into deploy/.

Run after build_database.py and train_models.py whenever the data or models
change, then commit deploy/:
    python scripts/package_for_deploy.py
"""

from __future__ import annotations

import gzip
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.dashboard.bootstrap import DB_PATH, DEPLOY_DB, DEPLOY_DIR, DEPLOY_MODEL, MODEL_PATH  # noqa: E402


def main() -> int:
    missing = [p for p in (DB_PATH, MODEL_PATH) if not p.is_file()]
    if missing:
        print("Missing:", ", ".join(map(str, missing)))
        print("Run scripts/build_database.py and scripts/train_models.py first.")
        return 1

    # make sure the copy is a consistent, compact snapshot
    with closing(sqlite3.connect(DB_PATH)) as conn:
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            print("The database failed its integrity check; not packaging it.")
            return 1
    DEPLOY_DIR.mkdir(exist_ok=True)
    with DB_PATH.open("rb") as fin, gzip.open(DEPLOY_DB, "wb", compresslevel=9) as fout:
        shutil.copyfileobj(fin, fout, length=1 << 20)
    shutil.copyfile(MODEL_PATH, DEPLOY_MODEL)

    for p in (DEPLOY_DB, DEPLOY_MODEL):
        print(f"{p.relative_to(PROJECT_ROOT)}  {p.stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
