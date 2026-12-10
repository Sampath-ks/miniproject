"""Canonical team names.

Renamed franchises and spelling variants map to one name so a team keeps a
single ``team_id`` across seasons. Genuinely different franchises (e.g.
Deccan Chargers vs Sunrisers Hyderabad) are NOT merged.
"""

from __future__ import annotations

TEAM_ALIASES = {
    # IPL renames
    "Delhi Daredevils": "Delhi Capitals",
    "Kings XI Punjab": "Punjab Kings",
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
    "Rising Pune Supergiants": "Rising Pune Supergiant",
    # SMAT spelling variants
    "Himachal": "Himachal Pradesh",
    "Hyderabad (India)": "Hyderabad",
}


def canonical_team(name: str | None) -> str | None:
    if name is None:
        return None
    name = name.strip()
    return TEAM_ALIASES.get(name, name)
