"""Refresh the data end to end without ever breaking the working copy.

    download -> unpack -> build a candidate database -> integrity checks
    -> compare with the current database -> train and evaluate the models

Everything happens in data/refresh/<date>/. Nothing in use is touched unless
every step passes AND --promote is given; then the current database, model and
raw folder are backed up and the candidate files are moved into place with
atomic renames. --package also refreshes deploy/ (commit and push it yourself).

Usage (from the project root):
    python scripts/refresh.py                       # build and check a candidate only
    python scripts/refresh.py --promote             # ... and make it the working data
    python scripts/refresh.py --promote --package   # ... and update deploy/
    python scripts/refresh.py --raw-dir <folder>    # use raw folders already on disk
    python scripts/refresh.py --accept-changes      # promote even if the comparison
                                                    # finds changed or removed matches

Exit code 0 = candidate ready (and promoted, if asked); 1 = stopped, nothing replaced.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import time
import urllib.request
import zipfile
from contextlib import closing
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path, PurePosixPath

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from src.config import config  # noqa: E402

# Cricsheet archives (ODC-By licence), one per raw folder
ARCHIVES = {
    "IPL": "https://cricsheet.org/downloads/ipl_male_csv2.zip",
    "SMAT": "https://cricsheet.org/downloads/sma_male_csv2.zip",
    "T20I": "https://cricsheet.org/downloads/t20s_male_csv2.zip",
}
ALLOWED_SUFFIXES = {".csv", ".txt"}
USER_AGENT = "cricket-analytics-refresh/1.0"


class RefreshError(RuntimeError):
    """A step failed; the working data has not been touched."""


@dataclass
class Paths:
    """Where the working copy lives (overridable in tests)."""
    raw: Path = config.dataset_dir
    db: Path = config.processed_dir / "cricket.db"
    model: Path = config.processed_dir / "models" / "performance.joblib"
    data_root: Path = config.dataset_dir.parent


@dataclass
class Candidate:
    work: Path
    raw: Path = field(init=False)
    db: Path = field(init=False)
    model: Path = field(init=False)
    report: Path = field(init=False)

    def __post_init__(self):
        self.raw = self.work / "raw"
        self.db = self.work / "cricket.db"
        self.model = self.work / "performance.joblib"
        self.report = self.work / "ml_report.json"


def step(msg: str) -> None:
    print(f"\n== {msg}", flush=True)


# ---------------------------------------------------------------- download
def download(work: Path) -> dict:
    """Download each archive; return {folder: {url, file, bytes, sha256}}."""
    out = {}
    (work / "zips").mkdir(parents=True, exist_ok=True)
    for folder, url in ARCHIVES.items():
        dest = work / "zips" / f"{folder}.zip"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        digest = hashlib.sha256()
        with urllib.request.urlopen(req, timeout=120) as resp, dest.open("wb") as fh:
            while chunk := resp.read(1 << 20):
                digest.update(chunk)
                fh.write(chunk)
        if not zipfile.is_zipfile(dest):
            raise RefreshError(f"{url} did not return a zip file")
        out[folder] = {"url": url, "file": str(dest), "bytes": dest.stat().st_size,
                       "sha256": digest.hexdigest()}
        print(f"  {folder}: {dest.stat().st_size / 1e6:.1f} MB")
    return out


def safe_members(zf: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
    """Members to extract: plain files at the top level with an allowed suffix.
    Anything with a directory part, '..', an absolute path or another suffix is
    refused (the archive is untrusted input)."""
    keep = []
    for m in zf.infolist():
        if m.is_dir():
            continue
        name = PurePosixPath(m.filename.replace("\\", "/"))
        if name.is_absolute() or len(name.parts) != 1 or ".." in name.parts:
            raise RefreshError(f"unsafe path in archive: {m.filename!r}")
        if name.suffix.lower() in ALLOWED_SUFFIXES:
            keep.append(m)
    return keep


def unpack(zips: dict, raw: Path) -> dict:
    """Extract each archive into raw/<folder>/; return match-file counts."""
    counts = {}
    for folder, info in zips.items():
        target = raw / folder
        target.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(info["file"]) as zf:
            for m in safe_members(zf):
                with zf.open(m) as src, (target / PurePosixPath(m.filename).name).open("wb") as dst:
                    shutil.copyfileobj(src, dst)
        counts[folder] = sum(1 for p in target.glob("*.csv") if not p.stem.endswith("_info"))
        if counts[folder] == 0:
            raise RefreshError(f"{folder}: the archive contained no match files")
        print(f"  {folder}: {counts[folder]} match files")
    return counts


def write_source(raw: Path, zips: dict) -> None:
    (raw / "SOURCE.json").write_text(json.dumps({
        "source": "Cricsheet (cricsheet.org)",
        "downloaded_on": date.today().isoformat(),
        "urls": [z["url"] for z in zips.values()],
        "sha256": {k: z["sha256"] for k, z in zips.items()},
    }, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- build + checks
def build(raw: Path, db: Path) -> None:
    from src.database.build import build_database

    result = build_database(raw, db)
    for table, n in result.table_counts.items():
        print(f"  {table:<20}{n:>10,}")
    if result.load_report.errors:
        print(f"  {len(result.load_report.errors)} files skipped (see the load report)")


def check_database(db: Path) -> list[str]:
    """Problems that block promotion (empty list = fine)."""
    problems = []
    # closing(), not "with connect()": the latter leaves the file open, and
    # Windows then refuses to rename it during --promote
    with closing(sqlite3.connect(db)) as c:
        if (r := c.execute("PRAGMA integrity_check").fetchone()[0]) != "ok":
            problems.append(f"integrity_check: {r}")
        if c.execute("PRAGMA foreign_key_check").fetchall():
            problems.append("foreign-key violations")
        for table in ("matches", "deliveries", "players", "batting_stats", "bowling_stats"):
            if c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0:
                problems.append(f"{table} is empty")
        per_comp = dict(c.execute("""SELECT c.code, COUNT(m.match_id) FROM competitions c
                                     LEFT JOIN matches m USING (competition_id) GROUP BY c.code"""))
        problems += [f"no {code} matches" for code, n in per_comp.items() if n == 0]
    return problems


def compare_with(current_db: Path, cand: Candidate, accept: bool) -> dict:
    """Regression check against the working database (skipped if there is none)."""
    if not current_db.is_file():
        print("  no current database: nothing to compare")
        return {}
    import compare_databases as cmp

    r = cmp.compare(current_db, cand.db)
    cmp.write_report(r, cand.work / "comparison.md", current_db, cand.db)
    ok, summary = cmp.verdict(r)
    print(f"  matches added {summary['added']}, removed {summary['removed']}, changed "
          f"{summary['changed_matches']}; player totals changed {summary['player_regressions']}")
    print(f"  full report: {cand.work / 'comparison.md'}")
    if not ok and not accept:
        raise RefreshError("the comparison found removed matches or changed player totals; "
                           "read comparison.md, then rerun with --accept-changes if they are "
                           "expected corrections")
    return summary


def train(cand: Candidate) -> dict:
    import train_models

    bundle = train_models.train(cand.db, cand.model, cand.report)
    if not bundle.metrics.get("targets"):
        raise RefreshError("training produced no evaluation")
    return {k: v["decision"]["used"] for k, v in bundle.metrics["targets"].items()}


# ---------------------------------------------------------------- promote
def _replace(src: Path, dst: Path, tries: int = 5) -> None:
    """Atomic rename over ``dst``; retried briefly because on Windows a reader
    holding the file open makes the rename fail for a moment."""
    for i in range(tries):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if i == tries - 1:
                raise
            time.sleep(1)


def promote(cand: Candidate, paths: Paths, stamp: str) -> list[str]:
    """Back up the working files, then move the candidate into place.
    The database and model are each swapped with one atomic rename, so the app
    always sees either the old or the new file, never a partial one."""
    done = []
    paths.db.parent.mkdir(parents=True, exist_ok=True)
    paths.model.parent.mkdir(parents=True, exist_ok=True)
    for live in (paths.db, paths.model):
        if live.is_file():
            backup = live.with_name(f"{live.stem}_{stamp}{live.suffix}.bak")
            shutil.copy2(live, backup)
            done.append(f"backed up {live.name} -> {backup.name}")
    _replace(cand.db, paths.db)
    done.append(f"database replaced: {paths.db}")
    _replace(cand.model, paths.model)
    done.append(f"model replaced: {paths.model}")
    if paths.raw.exists():
        archive = paths.data_root / f"raw_archive_{stamp}"
        n = 1
        while archive.exists():
            n += 1
            archive = paths.data_root / f"raw_archive_{stamp}_{n}"
        os.replace(paths.raw, archive)
        done.append(f"previous raw data kept in {archive.name}")
    os.replace(cand.raw, paths.raw)
    done.append(f"raw data replaced: {paths.raw}")
    return done


# ---------------------------------------------------------------- main
def run(args, paths: Paths = Paths()) -> int:
    stamp = date.today().isoformat()
    cand = Candidate(args.work or (paths.data_root / "refresh" / stamp))
    if cand.db.exists() or cand.raw.exists():
        raise RefreshError(f"{cand.work} already holds a candidate; remove it or pass --work")
    cand.work.mkdir(parents=True, exist_ok=True)
    summary = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "work": str(cand.work)}

    if args.raw_dir:
        step(f"Copying raw folders from {args.raw_dir}")
        shutil.copytree(args.raw_dir, cand.raw)
    else:
        step("Downloading from Cricsheet")
        try:
            zips = download(cand.work)
        except OSError as e:   # network errors, HTTP errors, disk full
            raise RefreshError(f"download failed: {e}") from e
        step("Unpacking")
        summary["files"] = unpack(zips, cand.raw)
        write_source(cand.raw, zips)

    step("Building the candidate database")
    build(cand.raw, cand.db)
    step("Checking the candidate database")
    problems = check_database(cand.db)
    if problems:
        raise RefreshError("; ".join(problems))
    print("  integrity ok, no foreign-key violations, every table and competition has rows")
    step("Comparing with the current database")
    summary["comparison"] = compare_with(paths.db, cand, args.accept_changes)
    step("Training and evaluating the models")
    summary["forecast_source"] = train(cand)

    if args.promote:
        step("Promoting the candidate")
        summary["promoted"] = promote(cand, paths, stamp)
        for line in summary["promoted"]:
            print(f"  {line}")
        if args.package:
            step("Packaging deploy/")
            import package_for_deploy
            if package_for_deploy.main() != 0:
                raise RefreshError("packaging failed (the working data is already updated)")
            print("  deploy/ updated: review, commit and push it yourself")
    else:
        print(f"\nCandidate ready in {cand.work}. Nothing in use was changed; "
              "rerun with --promote to use it.")
    (cand.work / "refresh_summary.json").write_text(json.dumps(summary, indent=2, default=str),
                                                    encoding="utf-8")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--promote", action="store_true", help="make the candidate the working data")
    ap.add_argument("--package", action="store_true", help="also refresh deploy/ (needs --promote)")
    ap.add_argument("--accept-changes", action="store_true",
                    help="allow removed matches or changed player totals")
    ap.add_argument("--raw-dir", type=Path, help="use these raw folders instead of downloading")
    ap.add_argument("--work", type=Path, help="work folder (default data/refresh/<date>)")
    args = ap.parse_args()
    if args.package and not args.promote:
        ap.error("--package needs --promote")
    try:
        return run(args)
    except RefreshError as e:
        print(f"\nSTOPPED: {e}\nThe working database, model and raw data were not changed.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
