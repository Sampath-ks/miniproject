"""Compare a candidate database (fresh Cricsheet download) with the current one.

Usage (from the project root):
    python scripts/compare_databases.py --old data/processed/cricket.db \
        --new <candidate.db> --out docs/data_refresh_report.md

Matches are joined on the Cricsheet match id and players on the Cricsheet
person id, so internal row ids may differ between the two builds.

The regression check is the important part: restricted to matches present in
BOTH databases, every player's runs, balls, outs, wickets and runs conceded
must be identical. A difference there means the source changed a scorecard or
the pipeline changed behaviour, and it is listed for review.

Exit code: 0 = no unexplained regression, 1 = differences need review.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pandas as pd


def _q(conn: sqlite3.Connection, sql: str) -> pd.DataFrame:
    return pd.read_sql_query(sql, conn)


def matches(conn) -> pd.DataFrame:
    return _q(conn, """
        SELECT m.source_match_id AS mid, c.code AS competition, m.season,
               m.match_date AS date, t1.name AS team1, t2.name AS team2,
               (SELECT COUNT(*) FROM deliveries d WHERE d.match_id = m.match_id) AS deliveries,
               (SELECT SUM(d.runs_off_bat + d.extras) FROM deliveries d
                 WHERE d.match_id = m.match_id) AS runs,
               (SELECT COUNT(*) FROM deliveries d WHERE d.match_id = m.match_id
                 AND d.player_dismissed_id IS NOT NULL) AS wickets
        FROM matches m
        JOIN competitions c ON c.competition_id = m.competition_id
        JOIN teams t1 ON t1.team_id = m.team1_id
        JOIN teams t2 ON t2.team_id = m.team2_id""")


def player_lines(conn, common: set) -> pd.DataFrame:
    """Per-player batting and bowling totals over the given match ids only."""
    ids = ",".join(f"'{m}'" for m in sorted(common))
    key = "COALESCE(p.cricsheet_id, 'name:' || p.name)"
    bat = _q(conn, f"""
        SELECT {key} AS pid, MAX(p.name) AS name, SUM(b.runs) AS runs,
               SUM(b.balls_faced) AS balls, SUM(b.is_out) AS outs
        FROM batting_stats b JOIN players p USING (player_id)
        JOIN matches m USING (match_id)
        WHERE m.source_match_id IN ({ids}) GROUP BY 1""")
    bowl = _q(conn, f"""
        SELECT {key} AS pid, MAX(p.name) AS name, SUM(w.wickets) AS wickets,
               SUM(w.runs_conceded) AS conceded, SUM(w.legal_balls) AS legal_balls
        FROM bowling_stats w JOIN players p USING (player_id)
        JOIN matches m USING (match_id)
        WHERE m.source_match_id IN ({ids}) GROUP BY 1""")
    return bat.merge(bowl, on=["pid", "name"], how="outer").fillna(0)


def counts(conn) -> dict:
    tables = ["matches", "deliveries", "players", "batting_stats", "bowling_stats"]
    out = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}
    out["players_needing_review"] = conn.execute(
        "SELECT COUNT(*) FROM players WHERE needs_review = 1").fetchone()[0]
    out["foreign_key_violations"] = len(conn.execute("PRAGMA foreign_key_check").fetchall())
    out["integrity"] = conn.execute("PRAGMA integrity_check").fetchone()[0]
    return out


def season_table(old: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    o = old.groupby(["competition", "season"]).size().rename("current")
    n = new.groupby(["competition", "season"]).size().rename("fresh")
    t = pd.concat([o, n], axis=1).fillna(0).astype(int)
    t["change"] = t["fresh"] - t["current"]
    return t.reset_index()


def compare(old_db: Path, new_db: Path) -> dict:
    # closed explicitly: an open handle stops the file being renamed on Windows
    with closing(sqlite3.connect(old_db)) as old_c, closing(sqlite3.connect(new_db)) as new_c:
        return _compare(old_c, new_c)


def _compare(old_c: sqlite3.Connection, new_c: sqlite3.Connection) -> dict:
    om, nm = matches(old_c), matches(new_c)
    common = set(om["mid"]) & set(nm["mid"])
    added = nm[~nm["mid"].isin(om["mid"])].sort_values("date")
    removed = om[~om["mid"].isin(nm["mid"])].sort_values("date")

    both = om.merge(nm, on="mid", suffixes=("_old", "_new"))
    changed = both[(both["deliveries_old"] != both["deliveries_new"])
                   | (both["runs_old"] != both["runs_new"])
                   | (both["wickets_old"] != both["wickets_new"])]

    po, pn = player_lines(old_c, common), player_lines(new_c, common)
    pl = po.merge(pn, on="pid", how="outer", suffixes=("_old", "_new")).fillna(0)
    stat_cols = ["runs", "balls", "outs", "wickets", "conceded", "legal_balls"]
    diff_mask = pd.Series(False, index=pl.index)
    for col in stat_cols:
        diff_mask |= pl[f"{col}_old"] != pl[f"{col}_new"]
    player_diffs = pl[diff_mask]

    # Where each unidentified person appears: in a playing XI, batting,
    # bowling, or only as a fielder (substitutes are often not in the register).
    unreviewed = _q(new_c, """
        SELECT p.name,
               (SELECT COUNT(*) FROM match_players mp WHERE mp.player_id = p.player_id) AS xi_matches,
               (SELECT COUNT(*) FROM deliveries d WHERE d.striker_id = p.player_id) AS balls_batted,
               (SELECT COUNT(*) FROM deliveries d WHERE d.bowler_id = p.player_id) AS balls_bowled,
               (SELECT COUNT(*) FROM deliveries d WHERE d.fielder_id = p.player_id) AS fielding_events,
               (SELECT GROUP_CONCAT(DISTINCT c.code || ' ' || m.season)
                  FROM deliveries d JOIN matches m ON m.match_id = d.match_id
                  JOIN competitions c ON c.competition_id = m.competition_id
                 WHERE p.player_id IN (d.striker_id, d.non_striker_id, d.bowler_id, d.fielder_id)
               ) AS seasons
        FROM players p WHERE p.needs_review = 1 ORDER BY xi_matches DESC, p.name""")

    return {
        "counts_current": counts(old_c), "counts_fresh": counts(new_c),
        "seasons": season_table(om, nm), "added": added, "removed": removed,
        "changed_matches": changed, "player_diffs": player_diffs,
        "unreviewed_players": unreviewed, "common_matches": len(common),
        "india_v_afghanistan_fresh": int(((nm["team1"] == "Afghanistan")
                                          | (nm["team2"] == "Afghanistan")).sum()),
    }


def _md_table(df: pd.DataFrame, max_rows: int = 60) -> str:
    if df.empty:
        return "_none_\n"
    shown = df.head(max_rows)
    head = "| " + " | ".join(map(str, shown.columns)) + " |\n"
    sep = "|" + "---|" * len(shown.columns) + "\n"
    body = "".join("| " + " | ".join(str(v) for v in row) + " |\n" for row in shown.values)
    more = f"\n_{len(df) - max_rows} more rows not shown._\n" if len(df) > max_rows else ""
    return head + sep + body + more


def write_report(r: dict, out: Path, old_db: Path, new_db: Path) -> None:
    co, cn = r["counts_current"], r["counts_fresh"]
    count_rows = pd.DataFrame([{"table": k, "current": co[k], "fresh": cn[k],
                                "change": (cn[k] - co[k]) if isinstance(co[k], int) else ""}
                               for k in co])
    added_by = (r["added"].groupby(["competition", "season"]).size().rename("matches")
                .reset_index())
    lines = [
        "# Data refresh comparison report\n",
        f"- Current database: `{old_db}`\n- Candidate database: `{new_db}`\n"
        f"- Matches present in both: {r['common_matches']:,}\n",
        "## Table counts and integrity\n", _md_table(count_rows),
        "## Matches by competition and season\n", _md_table(r["seasons"], 200),
        f"## Newly available matches ({len(r['added'])})\n", _md_table(added_by, 200),
        f"## Matches in the current database but not in the fresh download ({len(r['removed'])})\n",
        _md_table(r["removed"][["mid", "competition", "season", "date", "team1", "team2"]]),
        f"## Matches present in both whose deliveries, runs or wickets differ "
        f"({len(r['changed_matches'])})\n",
        _md_table(r["changed_matches"][["mid", "competition_old", "date_old", "deliveries_old",
                                        "deliveries_new", "runs_old", "runs_new",
                                        "wickets_old", "wickets_new"]]),
        f"## Regression: player totals over common matches that differ "
        f"({len(r['player_diffs'])})\n",
        "Restricted to matches in both databases, these should be identical.\n\n",
        _md_table(r["player_diffs"]),
        f"## Players without a Cricsheet id in the fresh build "
        f"({len(r['unreviewed_players'])})\n",
        "Kept as separate, flagged players (`needs_review = 1`); identities are never "
        "guessed from names.\n\n", _md_table(r["unreviewed_players"]),
        "## Afghanistan\n",
        f"Matches involving Afghanistan in the candidate build: "
        f"{r['india_v_afghanistan_fresh']}.\n",
    ]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(lines), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--old", type=Path, required=True)
    ap.add_argument("--new", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--json", type=Path, help="also write a machine-readable summary")
    args = ap.parse_args()

    r = compare(args.old, args.new)
    write_report(r, args.out, args.old, args.new)
    ok, summary = verdict(r)
    if args.json:
        args.json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print("RESULT:", "no unexplained regressions" if ok else "differences need review")
    return 0 if ok else 1


def verdict(r: dict) -> tuple[bool, dict]:
    """(ok, summary). ok = no match removed, no player total changed over the
    matches both databases share, and the fresh database is intact."""
    summary = {
        "counts_current": r["counts_current"], "counts_fresh": r["counts_fresh"],
        "added": len(r["added"]), "removed": len(r["removed"]),
        "changed_matches": len(r["changed_matches"]),
        "player_regressions": len(r["player_diffs"]),
        "unreviewed_players": len(r["unreviewed_players"]),
    }
    ok = (summary["removed"] == 0 and summary["player_regressions"] == 0
          and r["counts_fresh"]["integrity"] == "ok"
          and r["counts_fresh"]["foreign_key_violations"] == 0)
    return ok, summary


if __name__ == "__main__":
    sys.exit(main())
