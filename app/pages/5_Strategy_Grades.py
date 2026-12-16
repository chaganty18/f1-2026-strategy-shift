import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import lib                                   # noqa: E402
import pandas as pd                          # noqa: E402
import plotly.graph_objects as go            # noqa: E402
import streamlit as st                       # noqa: E402
from scipy.stats import kruskal              # noqa: E402

lib.page_setup("Strategy grades")
st.title("📝 2026 strategy report card")
lib.plain("Every lap, each team makes one call: <b>pit now</b> or <b>stay out</b>. I grade every call against the best "
          "option available <b>at that moment</b>, using only what the pit wall knew then (no hindsight about crashes "
          "or Safety Cars still to come). The difference is the <b>time lost</b> by that call.")
st.markdown("Grades by time lost: " + " &nbsp; ".join(
    f"{lib.badge(g)} {w}" for g, w in [("A", "under 0.5 s"), ("B", "under 1.5 s"), ("C", "under 3 s"),
                                         ("D", "under 6 s"), ("F", "6 s or more")]), unsafe_allow_html=True)
st.caption("Monaco isn't graded (overtaking is nearly impossible, so strategy there is all about track position). "
           "Stops that look forced, such as damage or a puncture, are flagged and left out.")

stops, drivers, events, dec = lib.load("stops"), lib.load("driver_grades"), lib.load("sc_events"), lib.load("decisions")
if stops.empty:
    st.warning("No grades exported yet.")
    st.stop()

tab3, tab1, tab2, tab4 = st.tabs(["🔁 Race replay", "🚩 Costliest calls", "🟡 Missed Safety Cars", "🏁 Teams"])

with tab1:
    strategic = stops[~stops.forced & stops.cost_s.notna()]
    c1, c2 = st.columns([1, 2])
    with c1:
        counts = strategic.grade.value_counts().reindex(list("ABCDF"), fill_value=0)
        fig = go.Figure(go.Bar(x=counts.index, y=counts.values, marker=dict(color=lib.SERIES[0], cornerradius=4),
                               hovertemplate="grade %{x}: %{y} stops<extra></extra>"))
        st.plotly_chart(lib.style(fig, 300, "Grade", "Pit stops"), width="stretch")
        st.caption(f"{len(strategic)} strategic stops graded; {int(stops.forced.sum())} flagged as possibly forced.")
    with c2:
        st.markdown("**The 15 costliest pit-stop decisions of 2026**")
        w = strategic.sort_values("cost_s", ascending=False).head(15)
        st.dataframe(pd.DataFrame({
            "Race": w.circuit, "Driver": w.driver.map(lib.full_name), "Team": w.team, "Lap": w.lap,
            "Tyres": w.change.map(lib.change_words), "Track": w.under,
            "Lost by waiting (s)": w.stayed_out_regret_s.round(1), "Lost at the stop (s)": w.stop_regret_s.round(1),
            "Total lost (s)": w.cost_s.round(1), "Grade": w.grade,
            "Model's best option": w.best_option_at_stop.map(lib.option_words)}),
            hide_index=True, width="stretch")
    lib.howto("<b>lost by waiting</b> = the team stopped too late (or let a Safety Car go by); <b>lost at the stop</b> = "
              "they stopped too early or picked the wrong tyre.")

with tab2:
    if events.empty:
        st.info("No missed Safety Car opportunities above 1 s.")
    else:
        only = st.toggle("Individual misses only (hide calls most of the field made together)", value=True)
        ev = events[~events.herd] if only else events
        e = ev.head(20)
        st.dataframe(pd.DataFrame({
            "Race": e.circuit, "Driver": e.driver.map(lib.full_name), "Team": e.team, "Safety Car on lap": e.first_lap,
            "Time lost (s)": e.cost_s.round(1),
            "Cars that also stayed out": e.cars_staying_out.astype(str) + " of " + e.field.astype(str)}),
            hide_index=True, width="stretch")
        st.markdown(
            "A Safety Car is the cheapest moment to change tyres, so missing one can be expensive.\n\n"
            "- **Individual misses**: a team stayed out while rivals pitted. The clearest evidence of a costly call.\n"
            "- **Herd decisions** (toggle off to see them): almost everyone stayed out together. Stopping alone "
            "loses places on track, which this model doesn't count, so these show its limits rather than mistakes."
        )

with tab3:
    race = lib.pick_race("grades", seasons=sorted(dec.season.unique()), default=(2026, "Melbourne"))
    d = dec[(dec.season == race.season) & (dec["round"] == race["round"])]
    if d.empty:
        st.info("This race is not graded.")
    else:
        g = drivers[(drivers.season == race.season) & (drivers["round"] == race["round"])].sort_values("strategy_cost_s")
        names = g.driver.tolist()
        default = names.index("LEC") if "LEC" in names else 0
        lib.race_facts(race)
        drv = st.selectbox("Driver", names, index=default,
                           format_func=lambda x: f"{lib.full_name(x)} · {g.set_index('driver').loc[x, 'strategy_cost_s']:.1f} s "
                                                 f"(grade {g.set_index('driver').loc[x, 'grade']})")
        x = d[d.driver == drv].sort_values("lap")
        gd = g.set_index("driver").loc[drv]
        st.markdown(lib.driver_card(drv, gd.team, big=f"{lib.badge(gd.grade)} {gd.strategy_cost_s:.1f} s",
                                    big_label="time lost to strategy"), unsafe_allow_html=True)
        worst = x.loc[x.regret_s.idxmax()] if x.regret_s.notna().any() else None
        if worst is not None and worst.regret_s > 0.3:
            when = {0: "", 1: " under a Safety Car", 2: " under a VSC"}[int(worst.state)]
            did = "staying out" if worst.action == "stay" else f"pitting for {lib.TYRE_NAMES.get(worst.new_compound, worst.new_compound)}"
            st.markdown(f"**Biggest moment:** {did} on lap {int(worst.lap)}{when} cost about **{worst.regret_s:.1f} s**. "
                        f"The model's best option there: *{lib.option_words(worst.best_option)}*.")
        else:
            st.markdown("**No single call cost more than a few tenths.** A clean strategy race.")
        fig = go.Figure(go.Bar(x=x.lap, y=x.regret_s.fillna(0), name="Time lost", marker=dict(color=lib.SERIES[1], cornerradius=2),
                               customdata=x[["action", "compound", "tyre_age", "best_option"]],
                               hovertemplate="lap %{x}: %{customdata[0]} on %{customdata[1]} (%{customdata[2]} laps)"
                                             "<br>regret %{y:.2f} s<br>best: %{customdata[3]}<extra></extra>"))
        lib.shade_neutral(fig, lib.race_status(race.season, race["round"]))
        for _, s in x[x.action == "pit"].iterrows():
            fig.add_vline(x=s.lap, line=dict(color=lib.TEXT2, width=1, dash="dot"),
                          annotation_text=f"pit → {lib.compound_short(s.new_compound)}",
                          annotation_font=dict(size=11, color=lib.TEXT2))
        st.plotly_chart(lib.style(fig, 340, "Lap", "Time lost by that lap's call (s)", legend_right=True), width="stretch")
        lib.howto("each bar is one lap's decision. No bar = the right call. Tall bars inside a grey Safety Car band "
                  "usually mean the team should have pitted then. Dotted lines are the actual pit stops.")
        with st.expander("Lap-by-lap decisions"):
            st.dataframe(x[["lap", "action", "compound", "tyre_age", "new_compound", "regret_s", "best_option", "note"]]
                         .round(2), hide_index=True, width="stretch")

with tab4:
    t = (drivers.groupby("team").agg(races=("round", "nunique"), median_cost_s=("strategy_cost_s", "median"),
                                    mean_cost_s=("strategy_cost_s", "mean"),
                                    share_A=("grade", lambda s: (s == "A").mean()))
               .sort_values("median_cost_s"))
    p = kruskal(*[x.strategy_cost_s.values for _, x in drivers.groupby("team")]).pvalue
    st.warning(f"**This is not a league table.** Statistically, the teams are indistinguishable (Kruskal-Wallis "
               f"p = {p:.2f}): with about 15 races each, gaps this size happen by chance. The real story is in "
               "individual calls, not team rankings.", icon="⚠️")
    st.dataframe(t.rename(columns={"races": "Races graded", "median_cost_s": "Typical time lost per race (s)",
                                   "mean_cost_s": "Average time lost per race (s)", "share_A": "Races graded A"})
                  .round(2).assign(**{"Races graded A": t.share_A.map("{:.0%}".format)}), width="stretch")
