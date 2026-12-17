"""Player explorer: every qualifying player on two chosen measures."""

import plotly.graph_objects as go
import streamlit as st

from src.dashboard import theme
from src.dashboard.common import chart, current_filters, empty_note, file_slug, run, style_fig, table

theme.page_header("Player explorer",
                  "Every player who meets the minimum, plotted on any two measures. The dashed "
                  "lines are the medians of the players shown.", eyebrow="Analysis")
f = current_filters()

BAT = {"runs": "Runs", "innings": "Innings", "average": "Average", "strike_rate": "Strike rate",
       "boundary_pct": "Boundary %", "dot_pct": "Dot ball %", "sixes": "Sixes",
       "fifties": "Fifties"}
BOWL = {"wickets": "Wickets", "innings": "Innings", "economy": "Economy",
        "average": "Average", "strike_rate": "Balls per wicket", "dot_pct": "Dot ball %"}
LOWER_BETTER = {"bowl": {"economy", "average", "strike_rate"}, "bat": {"dot_pct"}}

c1, c2, c3, c4 = st.columns([0.9, 0.9, 1, 1])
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
mark = st.multiselect("Highlight players", names, default=names[:3], max_selections=8,
                      key=f"ex_mark_{role}", help="Highlighted players are named on the chart.")

rest, hi = board[~board["name"].isin(mark)], board[board["name"].isin(mark)]
hover = (f"<b>%{{text}}</b><br>{measures[x]} %{{x:,.2f}}<br>{measures[y]} %{{y:,.2f}}"
         "<br>%{customdata:,} balls<extra></extra>")
fig = go.Figure()
fig.add_trace(go.Scatter(x=rest[x], y=rest[y], mode="markers", text=rest["name"],
                         customdata=rest["balls"], hovertemplate=hover, name="Other players",
                         marker=dict(size=8, color=theme.MUTED_MARK,
                                     line=dict(width=1, color=theme.RING))))
fig.add_trace(go.Scatter(x=hi[x], y=hi[y], mode="markers+text", text=hi["name"],
                         customdata=hi["balls"], hovertemplate=hover, name="Highlighted",
                         textposition="top center", textfont=dict(color=theme.INK, size=12),
                         marker=dict(size=11, color=theme.SERIES[0],
                                     line=dict(width=2, color=theme.RING))))
median_line = dict(color=theme.INK_3, width=1, dash="dash")
fig.add_vline(x=board[x].median(), line=median_line)
fig.add_hline(y=board[y].median(), line=median_line)
fig.update_xaxes(title=measures[x], showgrid=True, gridcolor=theme.GRID)
fig.update_yaxes(title=measures[y])
fig.update_layout(title=f"{measures[y]} against {measures[x]}")
chart(style_fig(fig, 520, legend=False), key=f"ex_scatter_{role}")

better = [measures[m] for m in (x, y) if m in LOWER_BETTER[role]]
theme.chart_note(f"{len(board)} {mode.lower()} with {int(min_balls)}+ balls",
                 caveat=f"lower is better for {' and '.join(better)}" if better else None)

theme.section("All players shown", "sorted by the vertical measure")
cols = {"name": "Player", "innings": "Inns", "balls": "Balls"}
cols.update({k: v for k, v in measures.items() if k not in cols})
table(board.sort_values(y, ascending=y in LOWER_BETTER[role]), cols, height=420,
      download=file_slug("explorer", mode, f"min{int(min_balls)}"))
