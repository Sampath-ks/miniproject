"""Build the unified SQLite database from the raw Cricsheet folders.

The build is all-or-nothing: everything is written to ``<db>.tmp`` and only
moved over the real database file once every table loaded and the integrity
checks passed. Re-running the build therefore never creates duplicates and a
failure never leaves a half-filled database behind.
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import pandas as pd

from src.cricket_rules import rules
from src.database import stats
from src.ingestion.cricsheet_reader import MatchRecord
from src.ingestion.sources import COMPETITION_NAMES, SOURCES, LoadReport, Source, iter_matches
from src.preprocessing.team_names import canonical_team

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def _int_or_none(value: Optional[str]) -> Optional[int]:
    try:
        return int(value) if value not in (None, "") else None
    except ValueError:
        return None


@dataclass
class _Registry:
    """Hands out stable internal ids for teams and players during one build."""

    teams: Dict[str, int] = field(default_factory=dict)
    team_types: Dict[str, Optional[str]] = field(default_factory=dict)
    players: Dict[str, int] = field(default_factory=dict)       # key -> player_id
    names: Dict[str, Counter] = field(default_factory=dict)     # key -> name counts

    def team(self, name: Optional[str], team_type: Optional[str] = None) -> Optional[int]:
        name = canonical_team(name)
        if name is None:
            return None
        if name not in self.teams:
            self.teams[name] = len(self.teams) + 1
        if team_type and not self.team_types.get(name):
            self.team_types[name] = team_type
        return self.teams[name]

    def player(self, name: Optional[str], cricsheet_id: Optional[str]) -> Optional[int]:
        """Resolve a player. The Cricsheet person id is the identity; a name is
        only used (and flagged for review) when the source gave no id."""
        if name is None:
            return None
        key = f"cs:{cricsheet_id}" if cricsheet_id else f"name:{name}"
        if key not in self.players:
            self.players[key] = len(self.players) + 1
            self.names[key] = Counter()
        self.names[key][name] += 1
        return self.players[key]

    def player_rows(self) -> pd.DataFrame:
        rows = []
        for key, pid in self.players.items():
            kind, ident = key.split(":", 1)
            rows.append({
                "player_id": pid,
                "cricsheet_id": ident if kind == "cs" else None,
                "name": self.names[key].most_common(1)[0][0],
                "needs_review": int(kind != "cs"),
            })
        return pd.DataFrame(rows)

    def team_rows(self) -> pd.DataFrame:
        return pd.DataFrame([{"team_id": tid, "name": n, "team_type": self.team_types.get(n)}
                             for n, tid in self.teams.items()])


@dataclass
class BuildResult:
    db_path: Path
    table_counts: Dict[str, int]
    load_report: LoadReport
    players_needing_review: List[str]


def _match_rows(m_id: int, comp_id: int, folder: str, rec: MatchRecord,
                reg: _Registry) -> Tuple[dict, List[dict], pd.DataFrame, List[dict]]:
    """Convert one MatchRecord into rows for matches / match_players / deliveries / innings."""
    info = rec.info
    team_type = info.get("team_type")
    t1 = reg.team(rec.teams[0], team_type)
    t2 = reg.team(rec.teams[1], team_type)

    def pid(name):
        if name is None or pd.isna(name):
            return None
        return reg.player(name, rec.registry.get(name))

    match = {
        "match_id": m_id,
        "source_match_id": rec.source_match_id,
        "competition_id": comp_id,
        "season": info.get("season"),
        "match_date": rec.start_date,
        "event_name": info.get("event"),
        "match_number": info.get("match_number"),
        "venue": info.get("venue"),
        "city": info.get("city") or None,
        "team1_id": t1,
        "team2_id": t2,
        "toss_winner_id": reg.team(info.get("toss_winner")),
        "toss_decision": info.get("toss_decision"),
        "winner_id": reg.team(info.get("winner")),
        "win_by_runs": _int_or_none(info.get("winner_runs")),
        "win_by_wickets": _int_or_none(info.get("winner_wickets")),
        "outcome": info.get("outcome"),
        "method": info.get("method"),
        "player_of_match_id": pid(info.get("player_of_match")),
        "source_format": rec.source_format,
        "source_folder": folder,
    }

    squad: Dict[int, int] = {}
    for team, name in rec.players:
        squad[pid(name)] = reg.team(team)

    d = rec.deliveries.copy()
    d["batting_team_id"] = d["batting_team"].map(lambda n: reg.team(n))
    d["bowling_team_id"] = d["bowling_team"].map(lambda n: reg.team(n))
    for src, dst in [("striker", "striker_id"), ("non_striker", "non_striker_id"),
                     ("bowler", "bowler_id"), ("player_dismissed", "player_dismissed_id"),
                     ("other_player_dismissed", "other_player_dismissed_id"),
                     ("fielder_1", "fielder_id")]:
        d[dst] = d[src].map(pid)

    # players who batted/bowled but are missing from the published XI
    for col, team_col in [("striker_id", "batting_team_id"), ("non_striker_id", "batting_team_id"),
                          ("bowler_id", "bowling_team_id")]:
        for p, t in d[[col, team_col]].dropna().drop_duplicates().itertuples(index=False):
            squad.setdefault(int(p), int(t))

    match_players = [{"match_id": m_id, "player_id": p, "team_id": t}
                     for p, t in squad.items() if p is not None and t is not None]

    d["match_id"] = m_id
    d["seq"] = d.groupby("innings").cumcount() + 1
    d["is_legal"] = rules.is_legal(d).astype(int)
    d["phase"] = rules.phase(d["over"])
    d = d.rename(columns={"over": "over_number"})

    innings = []
    for number, grp in d.groupby("innings", sort=True):
        first = grp.iloc[0]
        innings.append({
            "match_id": m_id,
            "innings_number": int(number),
            "batting_team_id": int(first["batting_team_id"]),
            "bowling_team_id": int(first["bowling_team_id"]),
            "is_super_over": int(number > rules.MAX_REGULAR_INNINGS),
        })
    return match, match_players, d, innings


DELIVERY_DB_COLUMNS = [
    "delivery_id", "innings_id", "match_id", "seq", "over_number", "ball_in_over", "phase",
    "striker_id", "non_striker_id", "bowler_id", "runs_off_bat", "extras", "wides", "noballs",
    "byes", "legbyes", "penalty", "is_legal", "wicket_type", "player_dismissed_id",
    "other_wicket_type", "other_player_dismissed_id", "fielder_id",
]


def _write(conn: sqlite3.Connection, table: str, df: pd.DataFrame) -> None:
    df.to_sql(table, conn, if_exists="append", index=False, chunksize=50_000)


SCHEMA_VERSION = 2   # 2 = adds the meta (provenance) table


def build_meta(raw_dir: Path, matches: pd.DataFrame) -> pd.DataFrame:
    """Provenance rows for the ``meta`` table.

    ``raw_dir/SOURCE.json`` (optional, written when the data is downloaded)
    supplies the download date and URLs; without it they are recorded as unknown.
    """
    source: Dict[str, object] = {}
    source_file = Path(raw_dir) / "SOURCE.json"
    if source_file.is_file():
        source = json.loads(source_file.read_text(encoding="utf-8"))
    dates = matches["match_date"].dropna()
    rows = {
        "schema_version": str(SCHEMA_VERSION),
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": str(source.get("source", "Cricsheet (cricsheet.org)")),
        "downloaded_on": str(source.get("downloaded_on", "unknown")),
        "download_urls": json.dumps(source.get("urls", [])),
        "first_match_date": str(dates.min()) if len(dates) else "",
        "last_match_date": str(dates.max()) if len(dates) else "",
    }
    return pd.DataFrame({"key": list(rows), "value": list(rows.values())})


def build_database(raw_dir: Path, db_path: Path, sources: List[Source] = SOURCES,
                   progress: Optional[Callable[[str, int, int], None]] = None) -> BuildResult:
    raw_dir, db_path = Path(raw_dir), Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = db_path.with_suffix(db_path.suffix + ".tmp")
    if tmp_path.exists():
        tmp_path.unlink()

    reg = _Registry()
    comp_codes = list(dict.fromkeys(s.competition for s in sources))
    comp_ids = {code: i for i, code in enumerate(comp_codes, start=1)}

    report = LoadReport()
    matches, match_players, innings_rows, delivery_frames = [], [], [], []
    for m_id, lm in enumerate(iter_matches(raw_dir, sources, report, progress), start=1):
        if len(lm.record.teams) != 2:
            report.errors.append(f"{lm.folder}/{lm.record.source_match_id}: not two teams")
            continue
        match, mp, d, inn = _match_rows(m_id, comp_ids[lm.competition], lm.folder,
                                        lm.record, reg)
        matches.append(match)
        match_players.extend(mp)
        innings_rows.extend(inn)
        if not d.empty:
            delivery_frames.append(d)

    # ---- assemble tables -------------------------------------------------
    innings_df = pd.DataFrame(innings_rows)
    innings_df.insert(0, "innings_id", range(1, len(innings_df) + 1))

    deliveries = pd.concat(delivery_frames, ignore_index=True)
    deliveries = deliveries.merge(
        innings_df[["innings_id", "match_id", "innings_number"]],
        left_on=["match_id", "innings"], right_on=["match_id", "innings_number"])
    deliveries = deliveries.sort_values(["innings_id", "seq"]).reset_index(drop=True)
    deliveries["delivery_id"] = range(1, len(deliveries) + 1)
    for col in ("striker_id", "non_striker_id", "bowler_id", "player_dismissed_id",
                "other_player_dismissed_id", "fielder_id"):
        deliveries[col] = deliveries[col].astype("Int64")
    deliveries = deliveries[DELIVERY_DB_COLUMNS]

    totals = stats.innings_totals(deliveries)
    innings_df = innings_df.merge(totals, on="innings_id", how="left")
    for col in ("total_runs", "wickets", "legal_balls", "extras"):
        innings_df[col] = innings_df[col].fillna(0).astype(int)

    bat = stats.batting_stats(deliveries, innings_df)
    bowl = stats.bowling_stats(deliveries, innings_df)
    mp_df = pd.DataFrame(match_players)
    perf = stats.player_performance(mp_df, bat, bowl)

    competitions = pd.DataFrame([{"competition_id": i, "code": c,
                                  "name": COMPETITION_NAMES.get(c, c)}
                                 for c, i in comp_ids.items()])
    players = reg.player_rows()

    # ---- write -----------------------------------------------------------
    tables = [
        ("competitions", competitions), ("teams", reg.team_rows()), ("players", players),
        ("matches", pd.DataFrame(matches)), ("match_players", mp_df),
        ("innings", innings_df), ("deliveries", deliveries),
        ("batting_stats", bat), ("bowling_stats", bowl), ("player_performance", perf),
        ("meta", build_meta(raw_dir, pd.DataFrame(matches))),
    ]
    conn = sqlite3.connect(tmp_path)
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        with conn:  # one transaction for all inserts
            for name, df in tables:
                _write(conn, name, df)
        violations = conn.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise RuntimeError(f"{len(violations)} foreign-key violations, e.g. {violations[:3]}")
        counts = {name: conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
                  for name, _ in tables}
    finally:
        conn.close()

    os.replace(tmp_path, db_path)
    review = players.loc[players["needs_review"] == 1, "name"].tolist()
    return BuildResult(db_path, counts, report, review)
