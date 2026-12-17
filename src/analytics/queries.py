"""Analytics queries for the dashboard.

Every function takes an open ``sqlite3.Connection`` plus a :class:`Filters`
and returns a pandas DataFrame. Rates are always computed from summed totals
(e.g. average = total runs / total dismissals), never by averaging averages.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

import pandas as pd

from src.cricket_rules.rules import BOWLER_WICKETS, NOT_OUT_KINDS


@dataclass(frozen=True)
class Filters:
    """Global dashboard filters.

    Attributes:
        competitions: Competition codes to include (empty = all).
        year_from / year_to: Inclusive range on the match date's year.
        indian_only: Restrict leaderboards to Indian players.
    """

    competitions: Tuple[str, ...] = ()
    year_from: int = 1900
    year_to: int = 2100
    indian_only: bool = True

    def where(self, alias: str = "m") -> Tuple[str, List]:
        clauses = [f"CAST(substr({alias}.match_date, 1, 4) AS INTEGER) BETWEEN ? AND ?"]
        params: List = [self.year_from, self.year_to]
        if self.competitions:
            marks = ",".join("?" * len(self.competitions))
            clauses.append(f"{alias}.competition_id IN "
                           f"(SELECT competition_id FROM competitions WHERE code IN ({marks}))")
            params.extend(self.competitions)
        return " AND ".join(clauses), params


# A player counts as Indian if they played SMAT (India's domestic T20) or
# represented India in a T20I.
INDIAN_PLAYERS_SQL = """
    SELECT DISTINCT mp.player_id
    FROM match_players mp
    JOIN matches m ON m.match_id = mp.match_id
    JOIN competitions c ON c.competition_id = m.competition_id
    JOIN teams t ON t.team_id = mp.team_id
    WHERE c.code = 'SMAT' OR t.name = 'India'
"""

_BOWLER_WKTS = "(" + ",".join(f"'{w}'" for w in sorted(BOWLER_WICKETS)) + ")"
_NOT_OUT = "(" + ",".join(f"'{w}'" for w in sorted(NOT_OUT_KINDS)) + ")"


def _df(conn: sqlite3.Connection, sql: str, params: Sequence = ()) -> pd.DataFrame:
    df = pd.read_sql_query(sql, conn, params=list(params))
    if df.empty:
        # SQLite gives untyped (object) columns for an empty result; make them
        # numeric so the rate calculations below still work and return empty.
        df = df.astype("float64")
    return df


def _rates_batting(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["average"] = (df["runs"] / df["outs"].where(df["outs"] > 0)).round(2)
    df["strike_rate"] = (df["runs"] * 100 / df["balls"].where(df["balls"] > 0)).round(2)
    return df


def _rates_bowling(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["economy"] = (df["runs"] * 6 / df["balls"].where(df["balls"] > 0)).round(2)
    df["average"] = (df["runs"] / df["wickets"].where(df["wickets"] > 0)).round(2)
    df["strike_rate"] = (df["balls"] / df["wickets"].where(df["wickets"] > 0)).round(2)
    df["overs"] = (df["balls"] // 6).astype(str) + "." + (df["balls"] % 6).astype(str)
    return df


# ---------------------------------------------------------------------------
# reference data
# ---------------------------------------------------------------------------

def year_bounds(conn: sqlite3.Connection) -> Tuple[int, int]:
    lo, hi = conn.execute("SELECT MIN(substr(match_date,1,4)), MAX(substr(match_date,1,4)) "
                          "FROM matches").fetchone()
    return int(lo), int(hi)


def competitions(conn: sqlite3.Connection) -> pd.DataFrame:
    return _df(conn, """
        SELECT c.code, c.name, COUNT(m.match_id) AS matches,
               MIN(m.match_date) AS first_match, MAX(m.match_date) AS last_match
        FROM competitions c LEFT JOIN matches m USING (competition_id)
        GROUP BY c.competition_id ORDER BY c.competition_id""")


def overview(conn: sqlite3.Connection) -> dict:
    one = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
    return {
        "matches": one("SELECT COUNT(*) FROM matches"),
        "deliveries": one("SELECT COUNT(*) FROM deliveries"),
        "players": one("SELECT COUNT(*) FROM player_performance"),
        "indian_players": one(f"SELECT COUNT(*) FROM ({INDIAN_PLAYERS_SQL})"),
        "teams": one("SELECT COUNT(*) FROM teams"),
    }


def players(conn: sqlite3.Connection, f: Filters, role: str = "any") -> pd.DataFrame:
    """Players with at least one batting/bowling record under the filters.

    role: ``"bat"``, ``"bowl"`` or ``"any"``.
    """
    where, params = f.where()
    sources = {
        "bat": [f"SELECT b.player_id FROM batting_stats b JOIN matches m USING (match_id) "
                f"WHERE {where} AND b.balls_faced > 0"],
        "bowl": [f"SELECT w.player_id FROM bowling_stats w JOIN matches m USING (match_id) "
                 f"WHERE {where}"],
    }
    parts = sources["bat"] + sources["bowl"] if role == "any" else sources[role]
    all_params = params * len(parts)
    indian = f"AND p.player_id IN ({INDIAN_PLAYERS_SQL})" if f.indian_only else ""
    return _df(conn, f"""
        SELECT p.player_id, p.name, COUNT(*) AS records
        FROM players p JOIN ({' UNION ALL '.join(parts)}) x USING (player_id)
        WHERE 1=1 {indian}
        GROUP BY p.player_id ORDER BY records DESC, p.name""", all_params)


# ---------------------------------------------------------------------------
# batting
# ---------------------------------------------------------------------------

def _batting_grouped(conn, f: Filters, group_sql: str, group_cols: str,
                     extra_where: str = "", extra_params: Sequence = ()) -> pd.DataFrame:
    where, params = f.where()
    df = _df(conn, f"""
        SELECT {group_sql},
               COUNT(*) AS innings, SUM(b.runs) AS runs, SUM(b.balls_faced) AS balls,
               SUM(b.is_out) AS outs, MAX(b.runs) AS highest,
               SUM(b.runs >= 50 AND b.runs < 100) AS fifties, SUM(b.runs >= 100) AS hundreds,
               SUM(b.fours) AS fours, SUM(b.sixes) AS sixes, SUM(b.dots) AS dots
        FROM batting_stats b
        JOIN matches m ON m.match_id = b.match_id
        JOIN competitions c ON c.competition_id = m.competition_id
        JOIN players p ON p.player_id = b.player_id
        WHERE {where} {extra_where}
        GROUP BY {group_cols}""", list(params) + list(extra_params))
    df = _rates_batting(df)
    df["dot_pct"] = (df["dots"] * 100 / df["balls"].where(df["balls"] > 0)).round(1)
    df["boundary_pct"] = ((df["fours"] + df["sixes"]) * 100
                          / df["balls"].where(df["balls"] > 0)).round(1)
    return df


def batting_summary(conn, player_id: int, f: Filters) -> pd.DataFrame:
    """Career batting split by competition, plus an 'All' row."""
    by_comp = _batting_grouped(conn, f, "c.code AS competition", "c.code",
                               "AND b.player_id = ?", [player_id])
    total = _batting_grouped(conn, f, "'All' AS competition", "b.player_id",
                             "AND b.player_id = ?", [player_id])
    return pd.concat([by_comp, total], ignore_index=True)


def batting_by_year(conn, player_id: int, f: Filters) -> pd.DataFrame:
    return _batting_grouped(conn, f, "CAST(substr(m.match_date,1,4) AS INTEGER) AS year",
                            "year", "AND b.player_id = ?", [player_id]).sort_values("year")


def batting_innings(conn, player_id: int, f: Filters) -> pd.DataFrame:
    where, params = f.where()
    return _df(conn, f"""
        SELECT m.match_date AS date, c.code AS competition,
               opp.name AS opponent, b.batting_position AS position,
               b.runs, b.balls_faced AS balls, b.fours, b.sixes, b.strike_rate,
               CASE WHEN b.is_out = 1 THEN b.dismissal_type ELSE 'not out' END AS dismissal
        FROM batting_stats b
        JOIN matches m ON m.match_id = b.match_id
        JOIN competitions c ON c.competition_id = m.competition_id
        JOIN teams opp ON opp.team_id = CASE WHEN m.team1_id = b.team_id
                                             THEN m.team2_id ELSE m.team1_id END
        WHERE {where} AND b.player_id = ?
        ORDER BY m.match_date, m.match_id""", params + [player_id])


def dismissal_types(conn, player_id: int, f: Filters) -> pd.DataFrame:
    where, params = f.where()
    return _df(conn, f"""
        SELECT b.dismissal_type, COUNT(*) AS count
        FROM batting_stats b JOIN matches m USING (match_id)
        WHERE {where} AND b.player_id = ? AND b.is_out = 1
        GROUP BY b.dismissal_type ORDER BY count DESC""", params + [player_id])


def batting_leaderboard(conn, f: Filters, min_balls: int = 100) -> pd.DataFrame:
    indian = f"AND b.player_id IN ({INDIAN_PLAYERS_SQL})" if f.indian_only else ""
    df = _batting_grouped(conn, f, "b.player_id, p.name", "b.player_id", indian)
    return df[df["balls"] >= min_balls].sort_values("runs", ascending=False)


# ---------------------------------------------------------------------------
# bowling
# ---------------------------------------------------------------------------

def _bowling_grouped(conn, f: Filters, group_sql: str, group_cols: str,
                     extra_where: str = "", extra_params: Sequence = ()) -> pd.DataFrame:
    where, params = f.where()
    df = _df(conn, f"""
        SELECT {group_sql},
               COUNT(*) AS innings, SUM(w.legal_balls) AS balls,
               SUM(w.runs_conceded) AS runs, SUM(w.wickets) AS wickets,
               SUM(w.maidens) AS maidens, SUM(w.dots) AS dots,
               SUM(w.fours_conceded) AS fours, SUM(w.sixes_conceded) AS sixes,
               SUM(w.wickets >= 4) AS four_wkt_hauls,
               SUM(w.wides) AS wides, SUM(w.noballs) AS noballs
        FROM bowling_stats w
        JOIN matches m ON m.match_id = w.match_id
        JOIN competitions c ON c.competition_id = m.competition_id
        JOIN players p ON p.player_id = w.player_id
        WHERE {where} {extra_where}
        GROUP BY {group_cols}""", list(params) + list(extra_params))
    df = _rates_bowling(df)
    df["dot_pct"] = (df["dots"] * 100 / df["balls"].where(df["balls"] > 0)).round(1)
    return df


def bowling_summary(conn, player_id: int, f: Filters) -> pd.DataFrame:
    by_comp = _bowling_grouped(conn, f, "c.code AS competition", "c.code",
                               "AND w.player_id = ?", [player_id])
    total = _bowling_grouped(conn, f, "'All' AS competition", "w.player_id",
                             "AND w.player_id = ?", [player_id])
    return pd.concat([by_comp, total], ignore_index=True)


def bowling_by_year(conn, player_id: int, f: Filters) -> pd.DataFrame:
    return _bowling_grouped(conn, f, "CAST(substr(m.match_date,1,4) AS INTEGER) AS year",
                            "year", "AND w.player_id = ?", [player_id]).sort_values("year")


def best_bowling(conn, player_id: int, f: Filters, limit: int = 10) -> pd.DataFrame:
    where, params = f.where()
    return _df(conn, f"""
        SELECT m.match_date AS date, c.code AS competition, opp.name AS opponent,
               w.wickets, w.runs_conceded AS runs, w.legal_balls AS balls, w.economy
        FROM bowling_stats w
        JOIN matches m ON m.match_id = w.match_id
        JOIN competitions c ON c.competition_id = m.competition_id
        JOIN teams opp ON opp.team_id = CASE WHEN m.team1_id = w.team_id
                                             THEN m.team2_id ELSE m.team1_id END
        WHERE {where} AND w.player_id = ?
        ORDER BY w.wickets DESC, w.runs_conceded ASC LIMIT ?""", params + [player_id, limit])


def wickets_by_type(conn, player_id: int, f: Filters) -> pd.DataFrame:
    where, params = f.where()
    return _df(conn, f"""
        SELECT d.wicket_type, COUNT(*) AS count
        FROM deliveries d JOIN matches m USING (match_id)
        JOIN innings i ON i.innings_id = d.innings_id
        WHERE {where} AND d.bowler_id = ? AND i.is_super_over = 0
              AND d.wicket_type IN {_BOWLER_WKTS}
        GROUP BY d.wicket_type ORDER BY count DESC""", params + [player_id])


def bowling_leaderboard(conn, f: Filters, min_balls: int = 120) -> pd.DataFrame:
    indian = f"AND w.player_id IN ({INDIAN_PLAYERS_SQL})" if f.indian_only else ""
    df = _bowling_grouped(conn, f, "w.player_id, p.name", "w.player_id", indian)
    return df[df["balls"] >= min_balls].sort_values("wickets", ascending=False)


# ---------------------------------------------------------------------------
# match phases (computed from deliveries)
# ---------------------------------------------------------------------------

def _phase_dismissals_sql(where: str, player_filter: str = "") -> str:
    """Dismissals per (phase, player), whoever was on strike.

    A batter can be out on a ball they did not face (e.g. run out at the
    non-striker's end), so dismissals are counted from ``player_dismissed_id``
    and ``other_player_dismissed_id`` rather than from the striker. Not-out
    kinds (retired hurt / not out) are excluded, matching ``batting_stats``.
    """
    return f"""
        SELECT x.phase, x.pid, COUNT(*) AS outs FROM (
            SELECT d.phase, d.player_dismissed_id AS pid, d.wicket_type AS kind
            FROM deliveries d JOIN matches m USING (match_id)
            JOIN innings i ON i.innings_id = d.innings_id
            WHERE {where} AND i.is_super_over = 0 AND d.player_dismissed_id IS NOT NULL
            UNION ALL
            SELECT d.phase, d.other_player_dismissed_id, d.other_wicket_type
            FROM deliveries d JOIN matches m USING (match_id)
            JOIN innings i ON i.innings_id = d.innings_id
            WHERE {where} AND i.is_super_over = 0 AND d.other_player_dismissed_id IS NOT NULL
        ) x
        WHERE x.kind NOT IN {_NOT_OUT} {player_filter}
        GROUP BY x.phase, x.pid"""


def batting_by_phase(conn, player_id: int, f: Filters) -> pd.DataFrame:
    where, params = f.where()
    df = _df(conn, f"""
        WITH faced AS (
            SELECT d.phase,
                   SUM(d.runs_off_bat) AS runs, SUM(d.wides = 0) AS balls,
                   SUM(d.runs_off_bat = 4) AS fours, SUM(d.runs_off_bat = 6) AS sixes,
                   SUM(d.wides = 0 AND d.runs_off_bat = 0) AS dots
            FROM deliveries d JOIN matches m USING (match_id)
            JOIN innings i ON i.innings_id = d.innings_id
            WHERE {where} AND d.striker_id = ? AND i.is_super_over = 0
            GROUP BY d.phase),
        outs AS ({_phase_dismissals_sql(where, "AND x.pid = ?")})
        SELECT ph.phase, COALESCE(f.runs, 0) AS runs, COALESCE(f.balls, 0) AS balls,
               COALESCE(o.outs, 0) AS outs, COALESCE(f.fours, 0) AS fours,
               COALESCE(f.sixes, 0) AS sixes, COALESCE(f.dots, 0) AS dots
        FROM (SELECT phase FROM faced UNION SELECT phase FROM outs) ph
        LEFT JOIN faced f ON f.phase = ph.phase
        LEFT JOIN outs o ON o.phase = ph.phase""",
             params + [player_id] + params + params + [player_id])
    df = _rates_batting(df)
    df["dot_pct"] = (df["dots"] * 100 / df["balls"].where(df["balls"] > 0)).round(1)
    df["boundary_pct"] = ((df["fours"] + df["sixes"]) * 100
                          / df["balls"].where(df["balls"] > 0)).round(1)
    return _order_phases(df)


def bowling_by_phase(conn, player_id: int, f: Filters) -> pd.DataFrame:
    where, params = f.where()
    df = _df(conn, f"""
        SELECT d.phase,
               SUM(d.is_legal) AS balls,
               SUM(d.runs_off_bat + d.wides + d.noballs) AS runs,
               SUM(CASE WHEN d.wicket_type IN {_BOWLER_WKTS} THEN 1 ELSE 0 END) AS wickets,
               SUM(d.is_legal = 1 AND d.runs_off_bat + d.wides + d.noballs = 0) AS dots,
               SUM(d.runs_off_bat = 4) AS fours, SUM(d.runs_off_bat = 6) AS sixes
        FROM deliveries d JOIN matches m USING (match_id)
        JOIN innings i ON i.innings_id = d.innings_id
        WHERE {where} AND d.bowler_id = ? AND i.is_super_over = 0
        GROUP BY d.phase""", params + [player_id])
    df = _rates_bowling(df)
    df["dot_pct"] = (df["dots"] * 100 / df["balls"].where(df["balls"] > 0)).round(1)
    return _order_phases(df)


def phase_leaderboard(conn, f: Filters, phase: str, role: str = "bat",
                      min_balls: int = 120) -> pd.DataFrame:
    """Top batters (by strike rate) or bowlers (by economy) in one phase."""
    where, params = f.where()
    indian_col = "d.striker_id" if role == "bat" else "d.bowler_id"
    indian = f"AND {indian_col} IN ({INDIAN_PLAYERS_SQL})" if f.indian_only else ""
    if role == "bat":
        df = _df(conn, f"""
            WITH faced AS (
                SELECT d.striker_id AS pid, SUM(d.runs_off_bat) AS runs,
                       SUM(d.wides = 0) AS balls, SUM(d.runs_off_bat IN (4, 6)) AS boundaries
                FROM deliveries d JOIN matches m USING (match_id)
                JOIN innings i ON i.innings_id = d.innings_id
                WHERE {where} AND d.phase = ? AND i.is_super_over = 0 {indian}
                GROUP BY d.striker_id HAVING balls >= ?),
            outs AS ({_phase_dismissals_sql(where, "AND x.phase = ?")})
            SELECT p.name, f.runs, f.balls, COALESCE(o.outs, 0) AS outs, f.boundaries
            FROM faced f JOIN players p ON p.player_id = f.pid
            LEFT JOIN outs o ON o.pid = f.pid""",
                 params + [phase, min_balls] + params + params + [phase])
        return _rates_batting(df).sort_values("strike_rate", ascending=False)
    df = _df(conn, f"""
        SELECT p.name, SUM(d.is_legal) AS balls,
               SUM(d.runs_off_bat + d.wides + d.noballs) AS runs,
               SUM(CASE WHEN d.wicket_type IN {_BOWLER_WKTS} THEN 1 ELSE 0 END) AS wickets
        FROM deliveries d JOIN matches m USING (match_id)
        JOIN innings i ON i.innings_id = d.innings_id
        JOIN players p ON p.player_id = d.bowler_id
        WHERE {where} AND d.phase = ? AND i.is_super_over = 0 {indian}
        GROUP BY d.bowler_id HAVING balls >= ?""", params + [phase, min_balls])
    return _rates_bowling(df).sort_values("economy")


def _order_phases(df: pd.DataFrame) -> pd.DataFrame:
    order = {"powerplay": 0, "middle": 1, "death": 2}
    return df.sort_values("phase", key=lambda s: s.map(order)).reset_index(drop=True)


# ---------------------------------------------------------------------------
# batter vs bowler
# ---------------------------------------------------------------------------

def head_to_head(conn, batter_id: int, bowler_id: int, f: Filters) -> pd.DataFrame:
    """Batter vs bowler, split by competition plus an 'All' row."""
    where, params = f.where()
    sql = f"""
        SELECT {{grp}} AS competition,
               COUNT(DISTINCT d.match_id) AS matches,
               SUM(d.wides = 0) AS balls, SUM(d.runs_off_bat) AS runs,
               SUM(CASE WHEN d.player_dismissed_id = d.striker_id
                   AND d.wicket_type IN {_BOWLER_WKTS} THEN 1 ELSE 0 END) AS dismissals,
               SUM(d.wides = 0 AND d.runs_off_bat = 0) AS dots,
               SUM(d.runs_off_bat = 4) AS fours, SUM(d.runs_off_bat = 6) AS sixes
        FROM deliveries d JOIN matches m USING (match_id)
        JOIN competitions c ON c.competition_id = m.competition_id
        JOIN innings i ON i.innings_id = d.innings_id
        WHERE {where} AND d.striker_id = ? AND d.bowler_id = ? AND i.is_super_over = 0
        {{group_by}}"""
    p = params + [batter_id, bowler_id]
    by_comp = _df(conn, sql.format(grp="c.code", group_by="GROUP BY c.code"), p)
    total = _df(conn, sql.format(grp="'All'", group_by=""), p)
    df = pd.concat([by_comp, total], ignore_index=True)
    df = df[pd.to_numeric(df["balls"], errors="coerce").fillna(0) > 0].reset_index(drop=True)
    if df.empty:
        return df
    df["strike_rate"] = (df["runs"] * 100 / df["balls"]).round(2)
    df["average"] = (df["runs"] / df["dismissals"].where(df["dismissals"] > 0)).round(2)
    df["dot_pct"] = (df["dots"] * 100 / df["balls"]).round(1)
    return df


def matchups(conn, player_id: int, f: Filters, role: str = "bat",
             min_balls: int = 12) -> pd.DataFrame:
    """All opponents of a batter (role='bat') or bowler (role='bowl')."""
    where, params = f.where()
    me, them = ("striker_id", "bowler_id") if role == "bat" else ("bowler_id", "striker_id")
    df = _df(conn, f"""
        SELECT p.player_id, p.name AS opponent,
               SUM(d.wides = 0) AS balls, SUM(d.runs_off_bat) AS runs,
               SUM(CASE WHEN d.player_dismissed_id = d.striker_id
                   AND d.wicket_type IN {_BOWLER_WKTS} THEN 1 ELSE 0 END) AS dismissals,
               SUM(d.wides = 0 AND d.runs_off_bat = 0) AS dots
        FROM deliveries d JOIN matches m USING (match_id)
        JOIN innings i ON i.innings_id = d.innings_id
        JOIN players p ON p.player_id = d.{them}
        WHERE {where} AND d.{me} = ? AND i.is_super_over = 0
        GROUP BY d.{them} HAVING balls >= ?
        ORDER BY balls DESC""", params + [player_id, min_balls])
    if df.empty:
        return df.assign(strike_rate=pd.Series(dtype=float), average=pd.Series(dtype=float))
    df["strike_rate"] = (df["runs"] * 100 / df["balls"]).round(2)
    df["average"] = (df["runs"] / df["dismissals"].where(df["dismissals"] > 0)).round(2)
    return df


# ---------------------------------------------------------------------------
# batting position
# ---------------------------------------------------------------------------

def batting_by_position(conn, player_id: int, f: Filters) -> pd.DataFrame:
    df = _batting_grouped(conn, f, "b.batting_position AS position", "b.batting_position",
                          "AND b.player_id = ?", [player_id])
    return df.sort_values("position").reset_index(drop=True)


def best_position(df: pd.DataFrame, min_innings: int = 5) -> Optional[pd.Series]:
    """Pick the position with the best combined score among positions with
    enough innings. Score = average x strike rate / 100 ("batting impact"):
    rewards both scoring consistently and scoring quickly."""
    ok = df[(df["innings"] >= min_innings) & df["average"].notna() & df["strike_rate"].notna()]
    if ok.empty:
        return None
    scored = ok.assign(impact=(ok["average"] * ok["strike_rate"] / 100).round(2))
    return scored.sort_values("impact", ascending=False).iloc[0]


# ---------------------------------------------------------------------------
# player profile, recent form, heatmaps
# ---------------------------------------------------------------------------

def bowling_innings(conn, player_id: int, f: Filters) -> pd.DataFrame:
    """Every bowling innings in date order (for recent form)."""
    where, params = f.where()
    return _df(conn, f"""
        SELECT m.match_date AS date, c.code AS competition, opp.name AS opponent,
               w.legal_balls AS balls, w.runs_conceded AS runs, w.wickets, w.economy
        FROM bowling_stats w
        JOIN matches m ON m.match_id = w.match_id
        JOIN competitions c ON c.competition_id = m.competition_id
        JOIN teams opp ON opp.team_id = CASE WHEN m.team1_id = w.team_id
                                             THEN m.team2_id ELSE m.team1_id END
        WHERE {where} AND w.player_id = ?
        ORDER BY m.match_date, m.match_id""", params + [player_id])


def player_identity(conn, player_id: int) -> dict:
    """Who the player is, over the whole database (filters are not applied):
    name, matches, first/last match date, matches per competition, most recent
    team and whether they meet the Indian-player rule."""
    name = conn.execute("SELECT name FROM players WHERE player_id = ?",
                        (player_id,)).fetchone()[0]
    span = conn.execute("""
        SELECT COUNT(DISTINCT mp.match_id), MIN(m.match_date), MAX(m.match_date)
        FROM match_players mp JOIN matches m ON m.match_id = mp.match_id
        WHERE mp.player_id = ?""", (player_id,)).fetchone()
    comps = conn.execute("""
        SELECT c.code, COUNT(DISTINCT m.match_id)
        FROM match_players mp JOIN matches m ON m.match_id = mp.match_id
        JOIN competitions c ON c.competition_id = m.competition_id
        WHERE mp.player_id = ? GROUP BY c.code ORDER BY c.competition_id""",
                         (player_id,)).fetchall()
    last_team = conn.execute("""
        SELECT t.name FROM match_players mp JOIN matches m ON m.match_id = mp.match_id
        JOIN teams t ON t.team_id = mp.team_id
        WHERE mp.player_id = ? ORDER BY m.match_date DESC, m.match_id DESC LIMIT 1""",
                             (player_id,)).fetchone()
    indian = conn.execute(f"SELECT 1 FROM ({INDIAN_PLAYERS_SQL}) WHERE player_id = ?",
                          (player_id,)).fetchone() is not None
    return {"name": name, "matches": span[0] or 0, "first_match": span[1],
            "last_match": span[2], "competitions": dict(comps),
            "last_team": last_team[0] if last_team else None, "indian": indian}


def phase_by_year(conn, player_id: int, f: Filters, role: str = "bat") -> pd.DataFrame:
    """Season x phase totals for one player: strike rate when batting,
    economy when bowling. Balls exclude wides (batting) or count legal balls
    only (bowling), as elsewhere."""
    where, params = f.where()
    if role == "bat":
        df = _df(conn, f"""
            SELECT CAST(substr(m.match_date, 1, 4) AS INTEGER) AS year, d.phase,
                   SUM(d.runs_off_bat) AS runs, SUM(d.wides = 0) AS balls
            FROM deliveries d JOIN matches m USING (match_id)
            JOIN innings i ON i.innings_id = d.innings_id
            WHERE {where} AND d.striker_id = ? AND i.is_super_over = 0
            GROUP BY year, d.phase""", params + [player_id])
        df["value"] = (df["runs"] * 100 / df["balls"].where(df["balls"] > 0)).round(1)
        return df
    df = _df(conn, f"""
        SELECT CAST(substr(m.match_date, 1, 4) AS INTEGER) AS year, d.phase,
               SUM(d.runs_off_bat + d.wides + d.noballs) AS runs, SUM(d.is_legal) AS balls
        FROM deliveries d JOIN matches m USING (match_id)
        JOIN innings i ON i.innings_id = d.innings_id
        WHERE {where} AND d.bowler_id = ? AND i.is_super_over = 0
        GROUP BY year, d.phase""", params + [player_id])
    df["value"] = (df["runs"] * 6 / df["balls"].where(df["balls"] > 0)).round(2)
    return df


def matchup_matrix(conn, f: Filters, batter_ids: Sequence[int],
                   bowler_ids: Sequence[int]) -> pd.DataFrame:
    """Every batter x bowler pair among the given players that has met.
    Dismissals are bowler-credited wickets, as in ``head_to_head``."""
    if not batter_ids or not bowler_ids:
        return pd.DataFrame(columns=["batter_id", "bowler_id", "balls", "runs", "dismissals",
                                     "strike_rate"])
    where, params = f.where()
    bats, bowls = ",".join("?" * len(batter_ids)), ",".join("?" * len(bowler_ids))
    df = _df(conn, f"""
        SELECT d.striker_id AS batter_id, d.bowler_id,
               SUM(d.wides = 0) AS balls, SUM(d.runs_off_bat) AS runs,
               SUM(CASE WHEN d.player_dismissed_id = d.striker_id
                   AND d.wicket_type IN {_BOWLER_WKTS} THEN 1 ELSE 0 END) AS dismissals
        FROM deliveries d JOIN matches m USING (match_id)
        JOIN innings i ON i.innings_id = d.innings_id
        WHERE {where} AND i.is_super_over = 0
              AND d.striker_id IN ({bats}) AND d.bowler_id IN ({bowls})
        GROUP BY d.striker_id, d.bowler_id""",
             params + list(batter_ids) + list(bowler_ids))
    df["strike_rate"] = (df["runs"] * 100 / df["balls"].where(df["balls"] > 0)).round(1)
    return df


# ---------------------------------------------------------------------------
# data provenance and coverage (Data & methodology page)
# ---------------------------------------------------------------------------

def meta(conn: sqlite3.Connection) -> dict:
    """Build provenance from the ``meta`` table ({} for databases built before it)."""
    try:
        return dict(conn.execute("SELECT key, value FROM meta").fetchall())
    except sqlite3.OperationalError:
        return {}


def coverage_by_year(conn: sqlite3.Connection) -> pd.DataFrame:
    """Matches and deliveries per competition per calendar year."""
    return _df(conn, """
        SELECT c.code AS competition, CAST(substr(m.match_date, 1, 4) AS INTEGER) AS year,
               COUNT(DISTINCT m.match_id) AS matches,
               (SELECT COUNT(*) FROM deliveries d JOIN matches m2 USING (match_id)
                 WHERE m2.competition_id = c.competition_id
                   AND substr(m2.match_date, 1, 4) = substr(m.match_date, 1, 4)) AS deliveries
        FROM matches m JOIN competitions c USING (competition_id)
        GROUP BY c.code, year ORDER BY c.code, year""")


def coverage_by_season(conn: sqlite3.Connection) -> pd.DataFrame:
    """Matches per competition season, with a flag for partial seasons.

    A domestic season (IPL, SMAT) is flagged ``partial`` when it has fewer than
    a quarter of that competition's median matches per season, e.g. a season
    where only the knockouts are in the source. T20I "seasons" are series
    labels, not tournaments, so they are never flagged.
    """
    df = _df(conn, """
        SELECT c.code AS competition, m.season, COUNT(*) AS matches,
               MIN(m.match_date) AS first_match, MAX(m.match_date) AS last_match
        FROM matches m JOIN competitions c USING (competition_id)
        GROUP BY c.code, m.season ORDER BY c.code, first_match""")
    if df.empty:
        return df.assign(partial=pd.Series(dtype=bool))
    median = df.groupby("competition")["matches"].transform("median")
    df["partial"] = df["competition"].isin(["IPL", "SMAT"]) & (df["matches"] < 0.25 * median)
    return df


def shortened_matches(conn: sqlite3.Connection) -> pd.DataFrame:
    """Matches where phases by fixed over number are approximate.

    rain_rule: matches decided by a rain rule (D/L, VJD).
    short_first_innings: a first innings that ended in under 20 overs without
    being bowled out, which usually means the match was shortened.
    """
    return _df(conn, """
        SELECT c.code AS competition,
               COUNT(DISTINCT CASE WHEN m.method IS NOT NULL THEN m.match_id END) AS rain_rule,
               COUNT(DISTINCT CASE WHEN i.innings_number = 1 AND i.legal_balls < 120
                                    AND i.wickets < 10 THEN m.match_id END) AS short_first_innings,
               COUNT(DISTINCT m.match_id) AS matches
        FROM matches m JOIN competitions c USING (competition_id)
        LEFT JOIN innings i ON i.match_id = m.match_id AND i.is_super_over = 0
        GROUP BY c.code ORDER BY c.competition_id""")
