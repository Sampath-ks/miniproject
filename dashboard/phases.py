"""Feature 5 - Match phase analysis (powerplay / middle / death).

Composition: an innings told in three chapters. A twenty-over track stays
at the top while the chapters scroll past; the phase being read lights up
on the track, and each chapter carries its figures and the same measure in
all three phases. Below, the seasons by phase as a heat map, then the
phase leaderboards as a re-sorting ranking."""

import streamlit as st

from src.analytics import grids
from src.dashboard import ui
from src.dashboard.blocks import heat_rows, num, rank_rows
from src.dashboard.common import (PHASE_LABELS, current_filters, empty_note, file_slug,
                                  player_name, player_picker, run, table)

f = current_filters()
ORDER = {"phase": ["powerplay", "middle", "death"]}
OVERS = {"powerplay": (1, 6), "middle": (7, 15), "death": (16, 20)}
NAMES = {"powerplay": "Powerplay", "middle": "Middle overs", "death": "Death"}
MIN_CELL_BALLS = 30   # a season-phase cell needs 5 overs before it is coloured


def season_grid(pid: int, role: str) -> None:
    """Seasons down, phases across: strike rate (batting) or economy (bowling)."""
    df = run("phase_by_year", pid, f, role)
    if df.empty or df["year"].nunique() < 2:
        return
    what, digits = ("Strike rate", 0) if role == "bat" else ("Economy", 2)
    g = grids.season_phase_grid(df, ORDER["phase"], MIN_CELL_BALLS, what, digits)
    for frame in (g.z, g.text, g.hover):          # column labels with their overs
        frame.columns = [PHASE_LABELS[c] for c in frame.columns]
    lo, hi = g.z.min().min(), g.z.max().max()
    span = (hi - lo) or 1.0
    g.z = 0.08 + 0.92 * (g.z - lo) / span        # colour runs from the lowest to the highest cell
    ui.block("heat", f"ph_{role}_grid", cols=list(g.z.columns), rows=heat_rows(g, scale=1.0), space="xl",
             head=dict(title=["Phase by season."],
                       note=f"{what} in each season and phase. "
                            + ("Brighter = faster scoring." if role == "bat" else "Brighter = more expensive.")),
             foot=f"Cells with fewer than {MIN_CELL_BALLS} balls are left empty.")


tab_player, tab_board = st.tabs(["Player by phase", "Phase leaderboards"])

with tab_player:
    with st.container(key="ctl_ph"):
        c1, c2, _ = st.columns([1.25, 1, 0.75], vertical_alignment="bottom")
        with c1:
            role_label = st.segmented_control("Role", ["Batting", "Bowling"], default="Batting",
                                              key="ph_role") or "Batting"
        role = "bat" if role_label == "Batting" else "bowl"
        with c2:
            pid = player_picker("Player", f, role, default="V Kohli" if role == "bat" else "JJ Bumrah",
                                key=f"ph_player_{role}")
    if pid is not None:
        if role == "bat":
            df = run("batting_by_phase", pid, f)
            figs = [("strike_rate", "Strike rate", 1, ""), ("average", "Average", 1, ""),
                    ("boundary_pct", "Boundaries", 1, "% of balls"), ("dot_pct", "Dots", 1, "% of balls")]
            cols = {"phase": "Phase", "runs": "Runs", "balls": "Balls", "outs": "Outs",
                    "average": "Avg", "strike_rate": "SR", "fours": "4s", "sixes": "6s",
                    "dot_pct": "Dot %", "boundary_pct": "Boundary %"}
            share_col, share = "runs", "runs scored"
            compare = ("strike_rate", "Strike rate in each phase", 1)
        else:
            df = run("bowling_by_phase", pid, f)
            figs = [("economy", "Economy", 2, "per over"), ("wickets", "Wickets", 0, ""),
                    ("strike_rate", "Balls per wicket", 1, ""), ("dot_pct", "Dots", 1, "% of balls")]
            cols = {"phase": "Phase", "overs": "Overs", "runs": "Runs", "wickets": "Wkts",
                    "economy": "Econ", "average": "Avg", "strike_rate": "SR",
                    "dot_pct": "Dot %", "fours": "4s", "sixes": "6s"}
            share_col, share = "balls", "balls bowled"
            compare = ("economy", "Economy in each phase (lower is better)", 2)

        if df.empty:
            empty_note()
        else:
            d = df.set_index("phase")
            here = [p for p in ORDER["phase"] if p in d.index]
            total = float(d[share_col].sum()) or 1.0
            name = player_name(pid)
            ui.block("timeline", f"ph_{role}_tl", space="l",
                     head=dict(title=[f"{name},", "over by over."],
                               note=f"{int(total):,} {share}. Scroll through the innings, or pick a phase on the track. "
                                    "Super overs are excluded; in rain-shortened matches the phases are approximate."),
                     phases=[dict(key=p, label=NAMES[p], overs=list(OVERS[p]),
                                  figures=[dict(label=lab, value=num(d.at[p, k]), digits=dg, unit=u) for k, lab, dg, u in figs],
                                  text=f"{100 * float(d.at[p, share_col]) / total:.0f}% of the {share}: "
                                       f"{int(d.at[p, share_col]):,}.")
                             for p in here],
                     compare=dict(label=compare[1], digits=compare[2],
                                  values={p: num(d.at[p, compare[0]]) for p in here}))
            season_grid(pid, role)
            with st.expander("Phases in numbers"):
                table(df, cols, download=file_slug(name, role, "phases"))

with tab_board:
    with st.container(key="ctl_ph_board"):
        c1, c2, c3 = st.columns(3, vertical_alignment="bottom")
        phase = c1.selectbox("Phase", ["powerplay", "middle", "death"], format_func=str.capitalize)
        role_label = c2.selectbox("Role", ["Batting", "Bowling"], key="ph_board_role")
        min_balls = c3.number_input("Minimum balls", 30, 3000, 180, step=30)
    role = "bat" if role_label == "Batting" else "bowl"
    # the ranking re-sorts by any measure, so it gets every qualifier; the table
    # and its CSV keep the top 25 by the phase's headline measure, as before
    full = run("phase_leaderboard", f, phase, role, int(min_balls))
    board = full.head(25)
    if board.empty:
        empty_note("players")
    elif role == "bat":
        ui.block("rank", "ph_board_bat", open=False, show=10, space="l",
                 head=dict(title=[f"{NAMES[phase]}:", "the fastest."],
                           note=f"Overs {OVERS[phase][0]}\u2013{OVERS[phase][1]}, {int(min_balls)} balls or more."),
                 rows=rank_rows(full, ["strike_rate", "runs", "average", "boundaries", "balls"], id_col="name"),
                 sorts=[dict(key="strike_rate", label="Strike rate", digits=2), dict(key="runs", label="Runs"),
                        dict(key="average", label="Average", digits=2), dict(key="boundaries", label="Boundaries")],
                 facts=[dict(key="runs", label="runs"), dict(key="balls", label="balls")])
        with st.expander("The leaderboard as a table"):
            table(board, {"name": "Player", "runs": "Runs", "balls": "Balls", "outs": "Outs",
                          "average": "Avg", "strike_rate": "SR", "boundaries": "4s+6s"},
                  height=520, download=file_slug(phase, "batting-leaders"))
    else:
        ui.block("rank", "ph_board_bowl", open=False, show=10, space="l",
                 head=dict(title=[f"{NAMES[phase]}:", "the tightest."],
                           note=f"Overs {OVERS[phase][0]}\u2013{OVERS[phase][1]}, {int(min_balls)} balls or more."),
                 rows=rank_rows(full, ["economy", "wickets", "average", "strike_rate", "overs"], id_col="name"),
                 sorts=[dict(key="economy", label="Economy", digits=2, asc=True), dict(key="wickets", label="Wickets"),
                        dict(key="average", label="Average", digits=2, asc=True),
                        dict(key="strike_rate", label="Strike rate", digits=2, asc=True)],
                 facts=[dict(key="overs", label="overs", digits=1), dict(key="wickets", label="wkts")])
        with st.expander("The leaderboard as a table"):
            table(board, {"name": "Player", "overs": "Overs", "runs": "Runs", "wickets": "Wkts",
                          "economy": "Econ", "average": "Avg", "strike_rate": "SR"},
                  height=520, download=file_slug(phase, "bowling-leaders"))
