"""Player explorer: every qualifying player on two chosen measures.

Composition: one large field of players. Changing a measure glides every
dot to its new place, so a player can be followed across measures; players
who stop qualifying fade where they stand. A search lights names and opens
profiles. Below, the same players as a ranking that re-sorts in place."""

import streamlit as st

from src.dashboard import ui
from src.dashboard.blocks import num, rank_rows
from src.dashboard.common import current_filters, empty_note, file_slug, run, table

f = current_filters()

BAT = {"runs": "Runs", "innings": "Innings", "average": "Average", "strike_rate": "Strike rate",
       "boundary_pct": "Boundary %", "dot_pct": "Dot ball %", "sixes": "Sixes",
       "fifties": "Fifties"}
BOWL = {"wickets": "Wickets", "innings": "Innings", "economy": "Economy",
        "average": "Average", "strike_rate": "Balls per wicket", "dot_pct": "Dot ball %"}
LOWER_BETTER = {"bowl": {"economy", "average", "strike_rate"}, "bat": {"dot_pct"}}
DIGITS = {"average": 2, "strike_rate": 2, "economy": 2, "boundary_pct": 1, "dot_pct": 1}

with st.container(key="ctl_ex"):
    c1, c2, c3, c4 = st.columns([0.9, 0.9, 1, 1], vertical_alignment="bottom")
    with c1:
        mode = st.segmented_control("Players", ["Batters", "Bowlers"], default="Batters",
                                    key="ex_mode") or "Batters"
    role = "bat" if mode == "Batters" else "bowl"
    measures = BAT if role == "bat" else BOWL
    keys = list(measures)
    with c2:
        min_balls = st.number_input("Minimum balls", 30, 5000, 300, step=30, key=f"ex_min_{role}",
                                    help="Balls faced (batters) or bowled (bowlers) under the filters.")
    with c3:
        x = st.selectbox("Across", keys, index=keys.index("average"), format_func=measures.get,
                         key=f"ex_x_{role}")
    with c4:
        y = st.selectbox("Up", keys, index=keys.index("strike_rate"), format_func=measures.get,
                         key=f"ex_y_{role}")

board = run("batting_leaderboard" if role == "bat" else "bowling_leaderboard", f,
            int(min_balls))
board = board.dropna(subset=[x, y])
if board.empty:
    empty_note("players with that many balls")
    st.stop()

names = board.sort_values(keys[0], ascending=False)["name"].tolist()
with st.container(key="ctl_ex_mark"):
    mark = st.multiselect("Highlight players", names, default=names[:3], max_selections=8,
                          key=f"ex_mark_{role}", help="Highlighted players are named on the chart.")
marked = [int(i) for i in board[board["name"].isin(mark)]["player_id"]]
better = [measures[m] for m in (x, y) if m in LOWER_BETTER[role]]

ui.act(ui.block(
    "scatter", f"ex_scatter_{role}", open=True, pick=False, medians=True, height=600, space="s",
    head=dict(title=[f"{len(board)} {mode.lower()},", f"{measures[y].lower()} against {measures[x].lower()}."],
              note=f"Every {mode.lower()[:-1]} with {int(min_balls)}+ balls under the filters. Dashed lines: the medians. "
                   "Hover a dot for the figures, click it to open the profile."),
    points=[dict(id=int(r["player_id"]), name=r["name"], sub=f"{int(r['balls']):,} balls",
                 v={k: num(r[k]) for k in measures}) for r in board.to_dict("records")],
    axes=[dict(key=k, label=v, digits=DIGITS.get(k, 0), lower=k in LOWER_BETTER[role]) for k, v in measures.items()],
    x=x, y=y, hl=marked,
    foot=f"Lower is better for {' and '.join(better)}." if better else ""))

ui.act(ui.block(
    "rank", f"ex_rank_{role}", open=True, show=12, space="xl",
    head=dict(title=["Ranked."], note="The same players on any measure. A name opens the profile."),
    rows=rank_rows(board, list(measures) + ["balls"]),
    sort=y,
    sorts=[dict(key=k, label=v, digits=DIGITS.get(k, 0), asc=k in LOWER_BETTER[role]) for k, v in measures.items()],
    facts=[dict(key="innings", label="inns"), dict(key="balls", label="balls")]))

with st.expander(f"All {len(board)} players as a table, sorted by {measures[y].lower()}"):
    cols = {"name": "Player", "innings": "Inns", "balls": "Balls"}
    cols.update({k: v for k, v in measures.items() if k not in cols})
    table(board.sort_values(y, ascending=y in LOWER_BETTER[role]), cols, height=420,
          download=file_slug("explorer", mode, f"min{int(min_balls)}"))
