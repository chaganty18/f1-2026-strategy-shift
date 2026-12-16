import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import lib                                   # noqa: E402
import plotly.graph_objects as go            # noqa: E402
import streamlit as st                       # noqa: E402

lib.page_setup("Race explorer")
st.title("🏎️ Race explorer")
lib.plain("Pick any dry race from 2022 to 2026 and replay it: who finished where, which tyres every driver used and "
          "when they stopped, and how lap times changed as tyres wore out and Safety Cars came out.")

race = lib.pick_race("explorer", default=(2026, "Melbourne"))
laps = lib.load("laps")
laps = laps[(laps.season == race.season) & (laps["round"] == race["round"])]
status = lib.race_status(race.season, race["round"])
lib.race_facts(race)
st.markdown(" ")

last = laps.sort_values("lap_number").groupby("driver").tail(1)
finish = last.sort_values(["lap_number", "position"], ascending=[False, True])
order = finish.driver.tolist()

# ---------------------------------------------------------------- podium + race story
cols = st.columns(3)
for i, (col, (_, r)) in enumerate(zip(cols, finish.head(3).iterrows())):
    col.markdown(lib.driver_card(r.driver, r.team, r.get("driver_number"), prefix=f"P{i + 1}",
                                 big=f"{int(laps[laps.driver == r.driver].pit_in.sum())}",
                                 big_label="pit stops"), unsafe_allow_html=True)

stops_per = laps.groupby("driver").pit_in.sum()
periods = lib.neutral_periods(status)
story = []
if periods:
    parts = [f"{k} on lap {a}" if a == b else f"{k} on laps {a}–{b}" for a, b, k in periods]
    story.append(f"The race was interrupted {len(periods)} time{'s' if len(periods) > 1 else ''}: " + ", ".join(parts) + ".")
else:
    story.append("No Safety Cars: a clean race decided on pure pace and tyre strategy.")
common = int(stops_per.mode().iloc[0]) if not stops_per.empty else 0
story.append(f"Most drivers stopped **{common} time{'s' if common != 1 else ''}**.")
st.markdown(" ".join(story))
lib.checker()

# ---------------------------------------------------------------- tyre strategies
st.subheader("Who used which tyres, and when")
st.markdown(lib.tyre_legend(), unsafe_allow_html=True)
stints = (laps.dropna(subset=["stint"]).groupby(["driver", "stint"])
              .agg(compound=("compound", "first"), start=("lap_number", "min"), end=("lap_number", "max"),
                   age_start=("tyre_life", "min"))
              .reset_index())
stints["laps"] = stints.end - stints.start + 1
fig = go.Figure()
for c in list(lib.DRY) + ["OTHER"]:
    s = stints[stints.compound == c] if c != "OTHER" else stints[~stints.compound.isin(lib.DRY)]
    if s.empty:
        continue
    fig.add_trace(go.Bar(
        y=s.driver, x=s.laps, base=s.start - 0.5, orientation="h", name=c.title() if c != "OTHER" else "Wet/other",
        marker=dict(color=lib.COMPOUND_COLORS.get(c, lib.OTHER_COLOR), line=dict(color="white", width=2),
                    cornerradius=4),
        customdata=s.assign(name=s.driver.map(lib.full_name))[["compound", "start", "end", "age_start", "name"]],
        hovertemplate="%{customdata[4]} · %{customdata[0]}<br>laps %{customdata[1]}–%{customdata[2]} "
                      "(set %{customdata[3]:.0f} laps old at start)<extra></extra>"))
lib.shade_neutral(fig, status, above=True)
fig.update_yaxes(categoryorder="array", categoryarray=order[::-1])
fig.update_layout(barmode="overlay")
fig.update_layout(showlegend=False)
st.plotly_chart(lib.style(fig, 24 * len(order) + 70, "Lap"), width="stretch")
lib.howto("each row is a driver, winner at the top. Each coloured block is one set of tyres; a gap between "
          "blocks is a pit stop. Grey bands are Safety Car / VSC periods, when stopping is cheap, so look for "
          "drivers who pitted inside them.")

# ---------------------------------------------------------------- lap times
st.subheader("Lap times, lap by lap")
chosen = st.multiselect("Compare up to 3 drivers", order, default=order[:3], max_selections=3,
                        format_func=lib.name_with_code)
if chosen:
    racing = laps[~laps.pit_in & laps.lap_time_s.notna()]
    clean = racing[racing.is_clean]
    lo = clean.lap_time_s.min() if not clean.empty else racing.lap_time_s.min()
    hi = (clean.lap_time_s.median() if not clean.empty else racing.lap_time_s.median()) * 1.07
    fig = go.Figure()
    for i, d in enumerate(chosen):
        x = laps[laps.driver == d].sort_values("lap_number")
        fig.add_trace(go.Scatter(
            x=x.lap_number, y=x.lap_time_s, mode="lines", name=lib.full_name(d), line=dict(width=2, color=lib.SERIES[i]),
            customdata=x[["compound", "tyre_life"]],
            hovertemplate="lap %{x}: %{y:.3f} s<br>%{customdata[0]}, %{customdata[1]:.0f} laps old<extra>" + d + "</extra>"))
        pits = x[x.pit_in]
        fig.add_trace(go.Scatter(x=pits.lap_number, y=[hi * 0.995] * len(pits), mode="markers", showlegend=False,
                                 marker=dict(symbol="triangle-down", size=10, color=lib.SERIES[i]),
                                 hovertemplate="pit, lap %{x}<extra>" + d + "</extra>"))
    lib.shade_neutral(fig, status)
    fig.update_yaxes(range=[lo - 0.5, hi])
    fig.update_layout(hovermode="x unified")
    st.plotly_chart(lib.style(fig, 400, "Lap", "Lap time (s)", legend_right=True), width="stretch")
    lib.howto("lower = faster. Lines creep upwards as tyres wear, then drop after a pit stop (▼) onto fresh tyres. "
              "Laps get faster overall as fuel burns off. Very slow laps (pit stops, Safety Cars) run off the top.")

with st.expander("Stint table"):
    st.dataframe(stints.sort_values(["driver", "stint"]).assign(driver=lambda t: t.driver.map(lib.full_name)).rename(columns={
        "driver": "Driver", "stint": "Stint", "compound": "Tyre", "start": "From lap", "end": "To lap",
        "age_start": "Tyre age at start", "laps": "Laps"}), hide_index=True, width="stretch")
