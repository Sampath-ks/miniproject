"""Make the dashboard runnable on a fresh machine (e.g. Streamlit Community Cloud).

The raw Cricsheet files are not in the repository, so a fresh clone cannot run
``scripts/build_database.py``. Instead ``deploy/`` holds a gzip-compressed copy
of the built database and the trained model; this module unpacks them into
``data/processed`` the first time the app starts.
"""

from __future__ import annotations

import gzip
import os
import shutil
from pathlib import Path

from src.config import config

DEPLOY_DIR = config.project_root / "deploy"
DEPLOY_DB = DEPLOY_DIR / "cricket.db.gz"
DEPLOY_MODEL = DEPLOY_DIR / "performance.joblib"

DB_PATH = config.processed_dir / "cricket.db"
MODEL_PATH = config.processed_dir / "models" / "performance.joblib"


def _unpack(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(dst.suffix + ".tmp")
    with gzip.open(src, "rb") as fin, tmp.open("wb") as fout:
        shutil.copyfileobj(fin, fout, length=1 << 20)
    os.replace(tmp, dst)  # atomic: a half-written file is never picked up


def ensure_artifacts() -> list[str]:
    """Unpack the deploy copies if the local ones are missing. Returns actions taken."""
    actions = []
    if not DB_PATH.is_file() and DEPLOY_DB.is_file():
        _unpack(DEPLOY_DB, DB_PATH)
        actions.append("database unpacked")
    if not MODEL_PATH.is_file() and DEPLOY_MODEL.is_file():
        MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(DEPLOY_MODEL, MODEL_PATH)
        actions.append("model copied")
    return actions
