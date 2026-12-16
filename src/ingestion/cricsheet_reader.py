"""Readers for Cricsheet CSV match files.

Two layouts exist in ``data/raw``:

* **Modern ("Ashwin") layout** - used by IPL, SMAT, T20I and T20_MENS_WORLDCUP.
  Each match is two files: ``<id>.csv`` (one row per delivery, with a header)
  and ``<id>_info.csv`` (``version`` / ``info,...`` lines).
* **Legacy ("original") layout** - used by T20_MENS. Each match is one file
  holding ``version``, ``info,...`` and header-less ``ball,...`` lines.

Both readers return a :class:`MatchRecord` whose ``deliveries`` DataFrame has
exactly :data:`DELIVERY_COLUMNS`, so later stages never care which layout a
match came from.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

# Unified per-delivery columns produced by both readers.
DELIVERY_COLUMNS: List[str] = [
    "innings",
    "over",
    "ball_in_over",
    "batting_team",
    "bowling_team",
    "striker",
    "non_striker",
    "bowler",
    "runs_off_bat",
    "extras",
    "wides",
    "noballs",
    "byes",
    "legbyes",
    "penalty",
    "wicket_type",
    "player_dismissed",
    "other_wicket_type",
    "other_player_dismissed",
    "fielder_1",
    "fielder_2",
    "fielder_3",
]

INT_COLUMNS = ["innings", "over", "ball_in_over", "runs_off_bat", "extras",
               "wides", "noballs", "byes", "legbyes", "penalty"]
TEXT_COLUMNS = [c for c in DELIVERY_COLUMNS if c not in INT_COLUMNS]

# Field positions of a legacy ``ball`` line (0-based, after splitting on commas).
# Documented: 0 'ball', 1 innings, 2 over.ball, 3 batting team, 4 striker,
# 5 non-striker, 6 bowler, 7 runs off bat, 8 extras, 9 wides, 10 no-balls,
# 11 byes, 12 leg-byes, 13 penalty, 14 wicket kind, 15 player dismissed.
# Undocumented trailing fields observed in the data: 16 delivery counter,
# 17 non-boundary flag, 18-20 fielders.
_LEGACY_FIELDS = {
    "innings": 1, "ball": 2, "batting_team": 3, "striker": 4, "non_striker": 5,
    "bowler": 6, "runs_off_bat": 7, "extras": 8, "wides": 9, "noballs": 10,
    "byes": 11, "legbyes": 12, "penalty": 13, "wicket_type": 14,
    "player_dismissed": 15, "fielder_1": 18, "fielder_2": 19, "fielder_3": 20,
}


class CricsheetFormatError(ValueError):
    """Raised when a file does not look like a Cricsheet match file."""


@dataclass
class MatchRecord:
    """One match, normalised from either Cricsheet layout.

    Attributes:
        source_match_id: Cricsheet match id (file name stem).
        info: Scalar match metadata (season, venue, winner, ...).
        teams: The two team names in Cricsheet order.
        dates: Match dates as ISO strings (usually one).
        players: ``(team, player_name)`` pairs from the playing XIs.
        registry: ``player_name -> Cricsheet person id``.
        deliveries: One row per delivery with :data:`DELIVERY_COLUMNS`.
        source_format: ``"modern"`` or ``"legacy"``.
        source_path: File the record was read from.
    """

    source_match_id: str
    info: Dict[str, str]
    teams: List[str]
    dates: List[str]
    players: List[Tuple[str, str]]
    registry: Dict[str, str]
    deliveries: pd.DataFrame
    source_format: str
    source_path: Path
    warnings: List[str] = field(default_factory=list)

    @property
    def start_date(self) -> Optional[str]:
        return self.dates[0] if self.dates else None


# ---------------------------------------------------------------------------
# info lines (shared by both layouts)
# ---------------------------------------------------------------------------

def _normalise_date(value: str) -> str:
    """Cricsheet writes dates as YYYY/MM/DD; store them as ISO YYYY-MM-DD."""
    return value.strip().replace("/", "-")


def parse_info_rows(rows: List[List[str]]) -> Tuple[Dict[str, str], List[str],
                                                    List[str], List[Tuple[str, str]],
                                                    Dict[str, str]]:
    """Parse ``info,...`` rows into (info, teams, dates, players, registry).

    Keys that repeat (``team``, ``date``, ``player``, ``registry``, ``umpire``)
    are collected into lists; every other key is kept as a scalar string. Keys
    with two values (``target_runs,2,169``) keep only the value.
    """
    info: Dict[str, str] = {}
    teams: List[str] = []
    dates: List[str] = []
    players: List[Tuple[str, str]] = []
    registry: Dict[str, str] = {}
    umpires: List[str] = []

    for row in rows:
        if len(row) < 3 or row[0] != "info":
            continue
        key, values = row[1], row[2:]
        if key == "team":
            teams.append(values[0])
        elif key == "date":
            dates.append(_normalise_date(values[0]))
        elif key == "player" and len(values) >= 2:
            players.append((values[0], values[1]))
        elif key == "registry" and len(values) >= 3 and values[0] == "people":
            registry[values[1]] = values[2]
        elif key == "umpire":
            umpires.append(values[0])
        else:
            info[key] = values[-1]

    if umpires:
        info["umpires"] = "; ".join(umpires)
    return info, teams, dates, players, registry


def _read_csv_rows(path: Path) -> List[List[str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return [row for row in csv.reader(handle) if row]


# ---------------------------------------------------------------------------
# delivery normalisation
# ---------------------------------------------------------------------------

def _split_ball(ball: pd.Series) -> Tuple[pd.Series, pd.Series]:
    """Split ``"12.3"`` into over 12 and ball 3.

    Parsed as text, not float: ``"0.10"`` (a 10th delivery after extras) must
    not become ``0.1``.
    """
    parts = ball.astype(str).str.strip().str.split(".", n=1, expand=True)
    if parts.shape[1] == 1:
        parts[1] = "0"
    return (pd.to_numeric(parts[0], errors="coerce"),
            pd.to_numeric(parts[1], errors="coerce"))


def _finalise_deliveries(df: pd.DataFrame, teams: List[str],
                         warnings: List[str]) -> pd.DataFrame:
    """Coerce types, fill bowling_team, and order columns."""
    for col in DELIVERY_COLUMNS:
        if col not in df.columns:
            df[col] = None

    if df["bowling_team"].isna().all() and len(teams) == 2:
        other = {teams[0]: teams[1], teams[1]: teams[0]}
        df["bowling_team"] = df["batting_team"].map(other)

    for col in INT_COLUMNS:
        numeric = pd.to_numeric(df[col], errors="coerce")
        if col in ("innings", "over", "ball_in_over") and numeric.isna().any():
            warnings.append(f"{int(numeric.isna().sum())} deliveries with unreadable '{col}'")
        df[col] = numeric.fillna(0).astype("int64")

    for col in TEXT_COLUMNS:
        text = df[col].astype("string").str.strip()
        df[col] = text.mask(text.isin(["", "nan", "None"]))

    return df[DELIVERY_COLUMNS].reset_index(drop=True)


# ---------------------------------------------------------------------------
# public readers
# ---------------------------------------------------------------------------

def read_modern_match(deliveries_path: Path) -> MatchRecord:
    """Read a modern-layout match from ``<id>.csv`` and its ``<id>_info.csv``."""
    deliveries_path = Path(deliveries_path)
    info_path = deliveries_path.with_name(f"{deliveries_path.stem}_info.csv")
    if not info_path.is_file():
        raise CricsheetFormatError(f"missing info file {info_path.name}")

    info, teams, dates, players, registry = parse_info_rows(_read_csv_rows(info_path))
    warnings: List[str] = []

    raw = pd.read_csv(deliveries_path, dtype=str, keep_default_na=False)
    if "ball" not in raw.columns or "striker" not in raw.columns:
        raise CricsheetFormatError(f"{deliveries_path.name} has no delivery header")

    raw["over"], raw["ball_in_over"] = _split_ball(raw["ball"])
    deliveries = _finalise_deliveries(raw, teams, warnings)

    return MatchRecord(
        source_match_id=deliveries_path.stem,
        info=info, teams=teams, dates=dates, players=players, registry=registry,
        deliveries=deliveries, source_format="modern",
        source_path=deliveries_path, warnings=warnings,
    )


def read_legacy_info(path: Path) -> Tuple[Dict[str, str], List[str]]:
    """Read only the ``info`` block of a legacy file (cheap pre-filter)."""
    rows: List[List[str]] = []
    with Path(path).open("r", encoding="utf-8", newline="") as handle:
        for row in csv.reader(handle):
            if not row:
                continue
            if row[0] == "ball":
                break
            rows.append(row)
    if not rows or rows[0][0] != "version":
        raise CricsheetFormatError(f"{Path(path).name} does not start with a version line")
    info, teams, *_ = parse_info_rows(rows)
    return info, teams


def read_legacy_match(path: Path) -> MatchRecord:
    """Read a legacy single-file match (``version`` + ``info`` + ``ball`` lines)."""
    path = Path(path)
    rows = _read_csv_rows(path)
    if not rows or rows[0][0] != "version":
        raise CricsheetFormatError(f"{path.name} does not start with a version line")

    info, teams, dates, players, registry = parse_info_rows(rows)
    warnings: List[str] = []

    ball_rows = [r for r in rows if r[0] == "ball"]
    records = []
    for r in ball_rows:
        r = r + [""] * (21 - len(r))
        records.append({name: r[idx] for name, idx in _LEGACY_FIELDS.items()})
    raw = pd.DataFrame(records, columns=list(_LEGACY_FIELDS))
    raw["over"], raw["ball_in_over"] = _split_ball(raw["ball"])
    deliveries = _finalise_deliveries(raw, teams, warnings)

    return MatchRecord(
        source_match_id=path.stem,
        info=info, teams=teams, dates=dates, players=players, registry=registry,
        deliveries=deliveries, source_format="legacy",
        source_path=path, warnings=warnings,
    )
