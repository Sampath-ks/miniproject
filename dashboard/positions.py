"""Feature 6 - Best historical batting position (a description of past results; the ML
experiment that tried to predict it is reported on the Model report page).

Composition: the batting order as a team sheet, 1 to 11. Each place shows how
often the batter went in there and the impact there; choosing a place slides
the selection and rolls a giant number and its figures. The best place is
selected first. Below, every place's impact and innings, and the places on
an average-against-strike-rate map."""

import streamlit as st

from src.analytics.queries import best_position
from src.dashboard import ui
from src.dashboard.blocks import masthead, name_lines, num
from src.dashboard.common import (current_filters, empty_note, file_slug, get_models,
                                  models_missing_note, player_name, player_picker, run, table)

LOW_SAMPLE_INNINGS = 15   # below this, the position ranking is flagged as tentative
f = current_filters()

with st.container(key="ctl_pos"):
    c1, c2, _ = st.columns([1, 1, 1], vertical_alignment="bottom")
    with c1:
        pid = player_picker("Batter", f, "bat", default="V Kohli", key="pos_player")
    with c2:
        min_inns = st.slider("Minimum innings at a position", 1, 30, 5)

if pid is not None:
    df = run("batting_by_position", pid, f)
    if df.empty:
        empty_note("innings")
        st.stop()
    df["impact"] = (df["average"] * df["strike_rate"] / 100).round(2)
    name = player_name(pid)

    best = best_position(df, min_inns)
    most = df.sort_values("innings", ascending=False).iloc[0]
    if best is None:
        masthead("pos_mh", name_lines(name), kicker="Batting position", size="m",
                 lede=f"No position has {min_inns}+ innings with a dismissal. Lower the minimum.")
    else:
        bp, mp = int(best["position"]), int(most["position"])
        if bp != mp:
            sub = f"Highest impact at number {bp}, though most innings have come at number {mp}."
        else:
            sub = f"Bats most often at the position with the highest impact so far, number {bp}."
        sub += (f" Based on {int(best['innings'])} innings at number {bp}: a record of what has "
                "happened, not a prediction.")
        masthead("pos_mh", name_lines(name), kicker="Batting position", size="m", lede=sub,
                 facts=[dict(k="Best historical position", v=f"Number {bp}"),
                        dict(k=f"Impact at {bp}", v=f"{best['impact']:.2f}"),
                        dict(k="Most innings at", v=f"Number {mp}")])
        if int(best["innings"]) < LOW_SAMPLE_INNINGS:
            ui.block("notes", "pos_warn", tone="warn",
                     items=[dict(b="Small sample.", text=f"This rests on {int(best['innings'])} innings at "
                                                          f"number {bp}. Treat it as tentative.")])

    ranked = set(df[(df["innings"] >= min_inns) & df["average"].notna() & df["strike_rate"].notna()]["position"].astype(int))
    ui.block("order", "pos_order", who=name, space="l", min=min_inns,
             best=int(best["position"]) if best is not None else None, most=int(most["position"]),
             slots=[dict(pos=int(r.position), inns=int(r.innings), runs=int(r.runs), avg=num(r.average),
                         sr=num(r.strike_rate), impact=num(r.impact), hs=num(r.highest),
                         ranked=int(r.position) in ranked)
                    for r in df.sort_values("position").itertuples()])
    st.caption("Choose a place in the order (click, or the arrow keys) to see the record there. "
               "Impact = average \u00d7 strike rate \u00f7 100.")

    dfp = df.sort_values("position")
    hl = [int(best["position"])] if best is not None else []
    ui.block("bars", "pos_bars", height=260, space="xl",
             head=dict(title=["Every place", "in the order."],
                       note=f"{int(df['innings'].sum())} innings at {len(df)} positions. "
                            f"Highlighted: the best position with {min_inns}+ innings."),
             sets=[dict(key=k, label=lab, digits=dg, unit=u, axis="cat",
                        bars=[dict(x=int(r.position), label=f"#{int(r.position)}", v=num(getattr(r, k)),
                                   hl=int(r.position) in hl,
                                   tip=f"{int(r.innings)} innings, {int(r.runs):,} runs") for r in dfp.itertuples()])
                   for k, lab, dg, u in (("impact", "Impact", 2, ""), ("innings", "Innings", 0, "innings"),
                                         ("average", "Average", 2, ""), ("strike_rate", "Strike rate", 2, ""))])

    ui.block("scatter", "pos_map", open=False, height=380, space="xl",
             head=dict(title=["Average against", "strike rate."], note="Each place in the order the batter has batted at."),
             points=[dict(id=int(r.position), name=f"#{int(r.position)}", sub=f"{int(r.innings)} innings",
                          v=dict(average=num(r.average), strike_rate=num(r.strike_rate), innings=num(r.innings),
                                 impact=num(r.impact))) for r in dfp.itertuples()],
             axes=[dict(key="average", label="Average", digits=1), dict(key="strike_rate", label="Strike rate", digits=1),
                   dict(key="innings", label="Innings", digits=0), dict(key="impact", label="Impact", digits=2)],
             x="average", y="strike_rate", hl=[int(p) for p in dfp["position"]], search=False)

    with st.expander("How this is worked out, and its limits"):
        st.markdown(
            f"""
**Impact = batting average × strike rate ÷ 100**: the runs a batter tends to make per
dismissal, weighted by how quickly they make them. Positions with fewer innings than the
minimum set above, or with no dismissal (so no average), are not ranked.

This describes **what has happened**, not what is optimal next time:
- A batter moved down the order often comes in with few overs left, so a lower average
  there can reflect the situation rather than ability.
- Positions are not assigned at random: a batter is usually sent in where the team expects
  them to do well.
- Opposition, venue and match situation are not taken into account.
- Positions with few innings are noisy; below {LOW_SAMPLE_INNINGS} innings the result is
  flagged as tentative.

A model that tried to predict a batter's best position did not beat simple baselines, so it
is not used here (see Model report).
""")

    with st.expander("Positions in numbers"):
        table(df, {"position": "Position", "innings": "Inns", "runs": "Runs", "balls": "Balls",
                   "outs": "Outs", "average": "Avg", "strike_rate": "SR", "impact": "Impact",
                   "highest": "HS", "fifties": "50s", "hundreds": "100s",
                   "boundary_pct": "Boundary %"},
              download=file_slug(name, "batting-positions"))

    with st.expander("Can machine learning predict the best position? (tested: not with this data)"):
        bundle = get_models()
        pos = bundle.metrics.get("best_position") if bundle else None
        if not pos:
            models_missing_note()
        else:
            st.markdown(
                f"""
We trained a model that learns which **batting styles** (strike rate, boundary %, dot %,
six share, balls per dismissal) succeed at which positions, and tested it on
**{pos['players_with_2plus_positions']} players it never saw**.

| Method | Picks the player's actual best position |
|---|---|
| ML style model | **{pos['top1_accuracy_model']:.0%}** |
| "Position they bat at most" | {pos['top1_accuracy_most_used_position']:.0%} |
| Random choice | {pos['top1_accuracy_random']:.0%} |

The model does **not** beat simple baselines, so its recommendations are not shown.
Players rarely bat far from their usual slot, so the data cannot reveal how a specific
player would do somewhere new. The recommendation above is therefore the
**historical** one, computed directly from the player's own innings.
""")
