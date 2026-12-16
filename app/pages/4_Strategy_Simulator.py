import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import lib                                   # noqa: E402
import numpy as np                           # noqa: E402
import pandas as pd                          # noqa: E402
import plotly.graph_objects as go            # noqa: E402
import streamlit as st                       # noqa: E402

from src.simulator import race as race_mod                                      # noqa: E402
from src.simulator.monte_carlo import candidates, sample_lap_states, simulate   # noqa: E402
from src.simulator.optimize import rank_strategies                             # noqa: E402

lib.page_setup("Strategy simulator")
st.title("🎲 Strategy simulator")
lib.plain("You're the strategist. Choose a race, and the simulator will (1) try <b>every possible tyre plan</b> with "
          "one or two pit stops, (2) <b>re-run the race thousands of times</b> with Safety Cars appearing at random, "
          "as they do in real life, and (3) tell you which plan wins most often. No maths needed: the answer "
          "comes out in plain words.")

# ---------------------------------------------------------------- step 1: race
st.markdown("### Step 1 · Choose a race")
race = lib.pick_race("sim", default=(2025, "Barcelona"))
tyre = lib.tyre_model_for(race.season, race["round"])
scm = lib.sc_model_for(race.circuit)
N = int(race.race_laps)
p_any_sc = 1 - (1 - scm.p_lap1_sc) * (1 - scm.sc_rate) ** (N - 1)
default_loss = lib.pit_loss_for(race.circuit)
lib.race_facts(race, [("⏱️ Typical pit stop", f"{default_loss:.0f} s"),
                      ("🚨 Safety Car odds", f"{p_any_sc:.0%}")])
if tyre is None or len(tyre.compounds) < 2:
    st.warning("This race doesn't have enough data on at least two tyre types to simulate. Please pick another race.")
    st.stop()
st.markdown("Tyres available: " + " &nbsp; ".join(f"{lib.chip(c)}{c.title()}" for c in tyre.compounds),
            unsafe_allow_html=True)

# ---------------------------------------------------------------- step 2: assumptions
st.markdown("### Step 2 · Set the assumptions (or keep the defaults)")
with st.form("sim"):
    c1, c2 = st.columns(2)
    with c1:
        pit_loss = st.slider("⏱️ Time lost per pit stop (seconds)", 10.0, 40.0, float(round(default_loss)), 1.0)
        st.caption(f"Driving slowly through the pit lane and changing tyres. Typical here: **{default_loss:.0f} s**. "
                   "Higher = stopping is more expensive, so plans with fewer stops win more.")
        factor = st.select_slider("🚨 Pit stop cost behind a Safety Car", [0.45, 0.6, 0.75], value=0.6,
                                  format_func=lambda v: f"{v:.0%} of normal")
        st.caption("Behind a Safety Car everyone drives slowly, so a stop costs less. 60% is the realistic default.")
    with c2:
        window = st.slider("🔁 Pit early for a Safety Car if it comes within … laps of a planned stop", 0, 12, 8)
        st.caption("Real teams often pit early to grab a cheap Safety Car stop. 0 = never change the plan.")
        n_sims = st.select_slider("🎲 Number of races to simulate", [500, 1000, 2000, 3000], value=1000)
        st.caption("More races = steadier results, but slower. 1,000 is plenty.")
    st.form_submit_button("▶ Run the simulation", type="primary")


@st.cache_data(show_spinner="Trying every tyre plan…")
def ranking(season, rnd, pit_loss):
    return rank_strategies(lib.tyre_model_for(season, rnd), N, pit_loss, max_stops=2, min_stint=5,
                           max_stint=lib.load_max_stint())


@st.cache_data(show_spinner="Simulating races with random Safety Cars…")
def monte_carlo(season, rnd, pit_loss, factor, window, n_sims):
    t = lib.tyre_model_for(season, rnd)
    plans = candidates(ranking(season, rnd, pit_loss), n=8)
    states = sample_lap_states(N, lib.sc_model_for(race.circuit), n_sims, seed=42)
    old = race_mod.SC_PIT_FACTOR
    try:
        race_mod.SC_PIT_FACTOR = factor
        flex = simulate(plans, t, N, pit_loss, states, flexible=True, window=window)
        fixed = simulate(plans, t, N, pit_loss, states, flexible=False)
    finally:
        race_mod.SC_PIT_FACTOR = old
    return flex, fixed, float((states == 1).any(axis=1).mean()), float((states == 2).any(axis=1).mean())


ranked = ranking(race.season, race["round"], pit_loss)
if ranked.empty:
    st.warning("No plan fits within the tyre limits seen in real races. Try a lower pit-stop time or another race.")
    st.stop()
flex, fixed, p_sc, p_vsc = monte_carlo(race.season, race["round"], pit_loss, factor, window, n_sims)

flex["gap_s"] = flex.race_time_s - flex.groupby("sim").race_time_s.transform("min")
# a plan "wins" a simulated race if it is fastest; exact ties share the win (3-way tie = a third each)
won = (flex.gap_s < 1e-6).astype(float)
flex["win"] = won / won.groupby(flex.sim).transform("sum")
summary = (flex.groupby("strategy")
               .agg(win_share=("win", "mean"), median_gap_s=("gap_s", "median"),
                    p90_gap_s=("gap_s", lambda x: x.quantile(0.9)))
               .sort_values(["win_share", "median_gap_s"], ascending=[False, True]))
summary["saved_by_reacting_s"] = (fixed.groupby("strategy").race_time_s.mean()
                                  - flex.groupby("strategy").race_time_s.mean()).reindex(summary.index)
summary["stops"] = [len(lib.parse_plan(p)) - 1 for p in summary.index]
pick = summary.index[0]
pk = summary.loc[pick]

# ---------------------------------------------------------------- step 3: answer
lib.checker()
st.markdown("### Step 3 · The answer")
st.markdown(
    f'<div class="pick"><div class="t">🏆 MY PICK FOR {race.circuit.upper()} {race.season}</div>'
    f'<div class="p">{lib.plan_words(pick)}</div>'
    f'<div>{int(pk.stops)} pit stop{"s" if pk.stops != 1 else ""} ({lib.pit_laps_text(pick)}). It was the fastest plan in '
    f'<b>{pk.win_share:.0%}</b> of {n_sims:,} simulated races.</div></div>', unsafe_allow_html=True)
st.plotly_chart(lib.strategy_strip([(f"#{i + 1} · wins {summary.loc[p, 'win_share']:.0%}", p)
                                    for i, p in enumerate(summary.index[:3])]), width="stretch")
lib.howto("each bar is a whole race from lap 1 to the finish. Each coloured block is one set of tyres, and the "
          "white gaps are pit stops. The top three plans are shown, best first.")

# why: one stop vs two stops, in a clean race
best_by_stops = ranked.groupby("stops").race_time_s.min()
why = []
if {1, 2} <= set(best_by_stops.index):
    diff = best_by_stops[1] - best_by_stops[2]
    if diff > 0:
        why.append(f"In a race with no Safety Car, the best **two-stop** plan beats the best one-stop by "
                   f"**{diff:.1f} s**: the extra stop costs about {pit_loss:.0f} s, but fresher tyres win that back and more.")
    else:
        why.append(f"In a race with no Safety Car, the best **one-stop** plan beats the best two-stop by "
                   f"**{-diff:.1f} s**: an extra stop costs about {pit_loss:.0f} s, more than fresh tyres can win back.")
elif set(best_by_stops.index) == {2}:
    why.append("No one-stop plan is possible here: one set of tyres can't last that long without going beyond the "
               "longest stints seen in real races, so two stops it is.")
elif set(best_by_stops.index) == {1}:
    why.append("Only one-stop plans fit here: a second stop can't pay for itself within the tyre limits seen in real races.")
why.append(f"Safety Cars appeared in **{p_sc:.0%}** of the simulated races and VSCs in **{p_vsc:.0%}**. Being ready to pit "
           f"early under one saves this plan about **{pk.saved_by_reacting_s:.1f} s** on average.")
if summary.win_share.iloc[0] < 0.5 and len(summary) > 1:
    why.append(f"It's close: the runner-up ({lib.plan_words(summary.index[1])}) wins {summary.win_share.iloc[1]:.0%} of the "
               "time. When plans are this close, Safety Car luck decides.")
st.markdown("#### Why this plan?")
for w in why:
    st.markdown(f"- {w}")

# which plan wins most often
st.markdown("#### How often each plan wins")
s = summary.iloc[::-1]
fig = go.Figure(go.Bar(
    x=s.win_share, y=[lib.plan_words(p) for p in s.index], orientation="h",
    marker=dict(color=[lib.COMPOUND_COLORS["SOFT"] if p == pick else lib.SERIES[0] for p in s.index], cornerradius=4),
    text=[f"{v:.0%}" for v in s.win_share], textposition="outside", cliponaxis=False,
    hovertemplate="%{y}<br>fastest in %{x:.0%} of simulated races<extra></extra>"))
fig.update_xaxes(tickformat=".0%", range=[0, max(0.05, s.win_share.max()) * 1.18])
st.plotly_chart(lib.style(fig, 46 * len(s) + 80, "Share of simulated races won"), width="stretch")
lib.howto("longer bar = this plan was the fastest more often. My pick is highlighted in red. When plans finish in "
          "exactly the same time (common when there's no Safety Car), they share that win, so the bars add up to 100%.")

st.markdown("#### All plans compared")
st.dataframe(pd.DataFrame({
    "Plan": [lib.plan_words(p) for p in summary.index],
    "Pit stops": summary.stops.values,
    "When to pit": [lib.pit_laps_text(p) for p in summary.index],
    "Wins": summary.win_share.map("{:.0%}".format).values,
    "Typical time behind the winner": summary.median_gap_s.map("{:.1f} s".format).values,
    "In an unlucky race": summary.p90_gap_s.map("{:.1f} s".format).values,
}), hide_index=True, width="stretch")
st.caption("'Typical time behind the winner' is the middle result over all simulated races; 'in an unlucky race' is "
           "a bad day (1 in 10). Small numbers in both columns = a dependable plan.")

with st.expander("💡 Things to try"):
    st.markdown("- Make pit stops **more expensive** (move the first slider right) and watch one-stop plans take over.\n"
                "- Set the Safety Car reaction to **0** to see how much flexibility is worth.\n"
                "- Compare the same track in **2025 and 2026** to see how the new rules changed the best plan.")
with st.expander("🔬 For analysts: spread of outcomes, clean-race ranking and the tyre model"):
    a = summary.iloc[::-1]
    fig = go.Figure()
    for name, r in a.iterrows():
        fig.add_trace(go.Scatter(x=[r.median_gap_s, r.p90_gap_s], y=[name, name], mode="lines",
                                 line=dict(color="#c9c9c9", width=2), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=a.median_gap_s, y=a.index, mode="markers", name="Median gap",
                             marker=dict(size=10, color=lib.SERIES[0], line=dict(color="white", width=2))))
    fig.add_trace(go.Scatter(x=a.p90_gap_s, y=a.index, mode="markers", name="90th percentile",
                             marker=dict(size=8, color="white", line=dict(color=lib.SERIES[0], width=2))))
    st.plotly_chart(lib.style(fig, 40 * len(a) + 100, "Gap to the fastest plan in the same simulated race (s)"),
                    width="stretch")
    st.dataframe(ranked.head(15)[["strategy", "stops", "pit_laps", "gap_s"]].round(2), hide_index=True, width="stretch")
    st.dataframe(pd.DataFrame({"fresh pace vs hardest (s)": tyre.offset_s, "wear (s/lap)": tyre.deg_s_per_lap})
                 .loc[list(tyre.compounds)].round(3), width="stretch")
st.caption("What the simulator doesn't know: traffic, overtaking difficulty, track position and team orders. It "
           "races one car in clean air, with tyre limits taken from real 2022–2026 stints.")
