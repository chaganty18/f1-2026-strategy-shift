import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import lib                                   # noqa: E402
import numpy as np                           # noqa: E402
import pandas as pd                          # noqa: E402
import plotly.graph_objects as go            # noqa: E402
import streamlit as st                       # noqa: E402

lib.page_setup("Tyre lab")
st.title("🛞 Tyre lab")
lib.plain("Every race, three tyres battle it out: " + lib.tyre_legend() + ". Softer tyres are faster when new "
          "but slow down quicker as they wear. For each race I measure two things per tyre: <b>how fast it is when "
          "new</b> and <b>how much slower it gets each lap</b>. That is the raw material for every strategy decision.")
with st.expander("The formula, for the curious"):
    st.markdown("lap time = driver pace + tyre's fresh pace + wear × tyre age + fuel × laps remaining. "
                "The simulator uses a version that must obey basic tyre physics (softer = faster when fresh and "
                "wears at least as fast), because a single race sometimes doesn't hold enough data to tell.")

race = lib.pick_race("tyre", default=(2025, "Barcelona"))
lib.race_facts(race)
st.markdown(" ")
m = lib.load("tyre_models")
row = m[(m.season == race.season) & (m["round"] == race["round"])]
if row.empty:
    st.warning("No tyre model for this race (fewer than two compounds with enough clean laps).")
    st.stop()
r = row.iloc[0]
tyre = lib.tyre_model_for(race.season, race["round"])

if r.constrained:
    st.warning(f"**This race's raw data told an impossible story** ({r.free_fit_issues.lower()}). That happens when "
               "too few drivers used a tyre. The 'constrained' numbers are the closest version that makes physical "
               "sense, and that is what the simulator uses.", icon="⚠️")
else:
    st.success("The raw data already makes physical sense here, so both versions agree.", icon="✅")

table = pd.DataFrame({
    "Tyre": [c.title() for c in lib.DRY],
    "Fresh pace vs hard (s), constrained": [r[f"offset_{c}"] - r["offset_HARD"] if np.isfinite(r["offset_HARD"]) else r[f"offset_{c}"] for c in lib.DRY],
    "Wear (s/lap), constrained": [r[f"deg_{c}"] for c in lib.DRY],
    "Fresh pace vs hard (s), free fit": [r[f"free_offset_{c}"] for c in lib.DRY],
    "Wear (s/lap), free fit": [r[f"free_deg_{c}"] for c in lib.DRY],
}).dropna(subset=["Wear (s/lap), constrained"])
soft_fast = tyre.offset_s.get("SOFT", float("nan")) - tyre.offset_s.get("HARD", float("nan"))
wear_gap = tyre.deg_s_per_lap.get("SOFT", np.nan) - tyre.deg_s_per_lap.get("HARD", np.nan)
if np.isfinite(soft_fast) and np.isfinite(wear_gap) and wear_gap > 0.005 and soft_fast < 0:
    st.markdown(f"**In this race:** a new soft was **{abs(soft_fast):.2f} s per lap faster** than a new hard, but lost "
                f"**{tyre.deg_s_per_lap['SOFT']:.3f} s** every lap as it aged vs **{tyre.deg_s_per_lap['HARD']:.3f} s** for "
                f"the hard. After about **{abs(soft_fast) / wear_gap:.0f} laps** "
                "the soft's head start is used up.")
st.dataframe(table.round(3), hide_index=True, width="stretch")
st.caption("Negative pace = faster than the hard tyre. Wear = seconds lost per lap of tyre age.")
st.caption(f"Fuel effect: {r.fuel_s_per_lap:.3f} s per lap of fuel (free fit {r.free_fuel_s_per_lap:.3f}).")

# ---------------------------------------------------------------- corrected laps vs model
laps = lib.load("laps")
laps = laps[(laps.season == race.season) & (laps["round"] == race["round"]) & laps.is_clean
            & laps.compound.isin(tyre.compounds)].copy()
laps["laps_remaining"] = race.race_laps - laps.lap_number
fit = (laps.compound.map(tyre.offset_s) + laps.compound.map(tyre.deg_s_per_lap) * laps.tyre_life
       + tyre.fuel_s_per_lap * laps.laps_remaining)
laps["driver_pace"] = (laps.lap_time_s - fit).groupby(laps.driver).transform("median")
laps["corrected"] = laps.lap_time_s - laps.driver_pace - tyre.fuel_s_per_lap * laps.laps_remaining

fig = go.Figure()
for c in tyre.compounds:
    d = laps[laps.compound == c]
    fig.add_trace(go.Scatter(x=d.tyre_life, y=d.corrected, mode="markers", name=f"{c.title()} laps",
                             marker=dict(size=6, color=lib.COMPOUND_COLORS[c], opacity=0.35), legendgroup=c,
                             customdata=d.assign(name=d.driver.map(lib.full_name))[["name", "lap_number"]],
                             hovertemplate="%{customdata[0]}, lap %{customdata[1]}<br>age %{x}: %{y:+.2f} s<extra></extra>"))
    age = np.arange(1, max(int(d.tyre_life.max()) if not d.empty else 30, 2) + 1)
    fig.add_trace(go.Scatter(x=age, y=tyre.offset_s[c] + tyre.deg_s_per_lap[c] * age, mode="lines",
                             name=f"{c.title()} model", legendgroup=c, line=dict(width=2.5, color=lib.COMPOUND_COLORS[c]),
                             hovertemplate="age %{x}: %{y:+.2f} s<extra>" + c.title() + " model</extra>"))
lo, hi = laps.corrected.quantile([0.01, 0.99]) if not laps.empty else (0, 1)
fig.update_yaxes(range=[lo - 0.3, hi + 0.3])
st.plotly_chart(lib.style(fig, 420, "Tyre age (laps)", "Relative lap time (s)"),
                width="stretch")
lib.howto("each dot is one racing lap, adjusted so drivers and fuel loads are comparable. Lines are the model. "
          "A steeper line = a tyre that wears out faster. Where the soft (red) line crosses the hard (blue) line, "
          "the soft has lost its speed advantage.")
