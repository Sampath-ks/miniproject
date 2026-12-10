"""Per-match data quality checks run right after reading a raw file.

Each check returns human-readable issue strings; an empty list means the match
passed. These checks never modify data - they only report.
"""

from __future__ import annotations

from typing import List

from src.ingestion.cricsheet_reader import MatchRecord


def check_match(record: MatchRecord) -> List[str]:
    issues: List[str] = []
    d = record.deliveries
    info = record.info

    if len(record.teams) != 2:
        issues.append(f"expected 2 teams, found {len(record.teams)}")
    if not record.dates:
        issues.append("no match date")
    if info.get("gender") not in (None, "male"):
        issues.append(f"gender is {info.get('gender')}")
    if d.empty:
        issues.append("no deliveries (abandoned or no-result match?)")
        return issues

    # extras column must equal the sum of its parts
    parts = d["wides"] + d["noballs"] + d["byes"] + d["legbyes"] + d["penalty"]
    bad_extras = int((parts != d["extras"]).sum())
    if bad_extras:
        issues.append(f"{bad_extras} deliveries where extras != wides+noballs+byes+legbyes+penalty")

    # every player who batted or bowled should be in a playing XI and the registry
    xi = {name for _, name in record.players}
    on_field = set(d["striker"].dropna()) | set(d["non_striker"].dropna()) | set(d["bowler"].dropna())
    missing_xi = sorted(on_field - xi)
    if xi and missing_xi:
        issues.append(f"players not in any XI: {', '.join(missing_xi[:5])}")
    missing_reg = sorted(on_field - set(record.registry))
    if missing_reg:
        issues.append(f"players without a Cricsheet id: {', '.join(missing_reg[:5])}")

    # first-innings total should match the recorded target (target = total + 1),
    # except when the target was revised (DLS) or the match had a super over
    target = info.get("target_runs")
    if target and target.isdigit() and not info.get("method"):
        first = d[d["innings"] == 1]
        total = int(first["runs_off_bat"].sum() + first["extras"].sum())
        if total + 1 != int(target):
            issues.append(f"1st-innings total {total} does not match target {target}")

    # deliveries must belong to one of the two teams
    unknown = set(d["batting_team"].dropna()) - set(record.teams)
    if unknown:
        issues.append(f"unknown batting team(s): {', '.join(sorted(unknown))}")

    return issues
