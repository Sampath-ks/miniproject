"""Cricket scoring rules used when deriving statistics from deliveries.

Keep every rule in one place so batting, bowling and phase calculations agree.
"""

from __future__ import annotations

import pandas as pd

# Dismissals credited to the bowler. Run outs, retirements, obstructing the
# field, handled the ball and timed out are not bowler wickets.
BOWLER_WICKETS = frozenset({
    "bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket",
})

# Dismissal kinds that do NOT count as the batter being out (for averages).
NOT_OUT_KINDS = frozenset({"retired hurt", "retired not out"})

# T20 phases by 0-based over number.
POWERPLAY_LAST_OVER = 5   # overs 1-6
MIDDLE_LAST_OVER = 14     # overs 7-15, death = 16-20

# In T20 data, innings 3+ are super overs; they are kept in deliveries but
# excluded from player statistics.
MAX_REGULAR_INNINGS = 2


def is_legal(deliveries: pd.DataFrame) -> pd.Series:
    """A legal ball counts toward the over: not a wide and not a no-ball."""
    return (deliveries["wides"] == 0) & (deliveries["noballs"] == 0)


def faced_by_batter(deliveries: pd.DataFrame) -> pd.Series:
    """Balls faced: every delivery except wides (no-balls do count as faced)."""
    return deliveries["wides"] == 0


def bowler_runs(deliveries: pd.DataFrame) -> pd.Series:
    """Runs charged to the bowler: bat runs + wides + no-balls (not byes/leg-byes)."""
    return deliveries["runs_off_bat"] + deliveries["wides"] + deliveries["noballs"]


def total_runs(deliveries: pd.DataFrame) -> pd.Series:
    return deliveries["runs_off_bat"] + deliveries["extras"]


def is_bowler_wicket(wicket_type: pd.Series) -> pd.Series:
    return wicket_type.isin(BOWLER_WICKETS)


def phase(over_number: pd.Series) -> pd.Series:
    """Map 0-based over number to 'powerplay' / 'middle' / 'death'."""
    out = pd.Series("death", index=over_number.index, dtype="object")
    out[over_number <= MIDDLE_LAST_OVER] = "middle"
    out[over_number <= POWERPLAY_LAST_OVER] = "powerplay"
    return out
