import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import lib                                   # noqa: E402
import pandas as pd                          # noqa: E402
import plotly.graph_objects as go            # noqa: E402
import streamlit as st                       # noqa: E402
from scipy.stats import wilcoxon             # noqa: E402

lib.page_setup("The 2026 shift")
F = lib.FINDINGS

st.markdown("""
<style>
.verdict{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:6px 0 8px}
.vcard{border-radius:14px;padding:16px 18px;background:#f7f8fa;border-top:5px solid #ec4647}
.vcard .q{font-size:.78rem;font-weight:800;letter-spacing:.1em;color:#666}
.vcard .a{font-size:1.45rem;font-weight:800;margin:4px 0 6px;color:#191919}
.vcard p{margin:0;color:#444;font-size:.95rem}
.changes{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:6px 0 10px}
.chg{background:#fff;border:1px solid #e6e8ec;border-radius:14px;padding:16px 18px;box-shadow:0 2px 6px rgba(0,0,0,.03)}
.chg .i{font-size:1.7rem}
.chg h4{margin:6px 0 6px;font-size:1.08rem}
.chg .ba{display:flex;flex-wrap:wrap;gap:6px 8px;align-items:center;margin:4px 0 8px;font-weight:700;font-size:.92rem}
.chg .ba span{white-space:nowrap}
.chg .ba .b{background:#eef0f3;border-radius:6px;padding:2px 8px;color:#555}
.chg .ba .a{background:#15151e;border-radius:6px;padding:2px 8px;color:#fff}
.chg p{margin:0;color:#444;font-size:.93rem}
.sec{font-size:.8rem;font-weight:800;letter-spacing:.12em;color:#ec4647;margin:26px 0 0}
.ok{background:#eef8f0;border-left:5px solid #0a7d2c;border-radius:8px;padding:12px 16px;margin:8px 0}
.no{background:#fdf0f0;border-left:5px solid #c62828;border-radius:8px;padding:12px 16px;margin:8px 0}
@media (max-width:1000px){.verdict,.changes{grid-template-columns:1fr}}
</style>
""", unsafe_allow_html=True)

st.title("📉 The 2026 shift")
lib.plain("In 2026 Formula 1 brought in the biggest rule change in its history: new engines, new aerodynamics, "
          "smaller and lighter cars, narrower tyres and two new teams. This page explains <b>what changed</b>, "
          "<b>what actually changed on track</b> (measured from the timing data), and the project's two big questions: "
          "<b>did prediction models built on 2022–2025 still work</b>, and <b>did tyres really start lasting longer?</b>")

st.markdown(f"""
<div class="verdict">
  <div class="vcard"><div class="q">WHAT CHANGED?</div><div class="a">Almost everything</div>
    <p>Engines, aerodynamics, car size, weight, tyres and the grid itself. Teams started from a blank sheet.</p></div>
  <div class="vcard" style="border-top-color:#f2a600"><div class="q">DID OLD MODELS STILL WORK?</div>
    <div class="a">Much less well</div>
    <p>Prediction skill fell from {F['skill_within']:.0%} to {F['skill_2026']:.0%}, and it didn't recover as the season went on.</p></div>
  <div class="vcard" style="border-top-color:#257de0"><div class="q">DO TYRES LAST LONGER?</div>
    <div class="a">Not really</div>
    <p>Averages say tyre wear halved, but comparing the same tracks shows no reliable change. It's a statistical illusion.</p></div>
</div>
""", unsafe_allow_html=True)

# ================================================================ A. the rulebook
st.markdown('<div class="sec">PART A</div>', unsafe_allow_html=True)
st.header("What changed in the rulebook")
st.markdown("""
<div class="changes">
  <div class="chg"><div class="i">⚡</div><h4>Power unit: half electric</h4>
    <div class="ba"><span class="b">Mostly engine</span>→<span class="a">≈ 50% electric</span></div>
    <p>About half the power now comes from the battery and half from the engine, which runs on advanced sustainable
    fuel. A complex heat-recovery part (the MGU-H) was removed. Drivers must manage their electrical energy every lap.</p></div>
  <div class="chg"><div class="i">🪽</div><h4>Active aerodynamics</h4>
    <div class="ba"><span class="b">DRS flap</span>→<span class="a">Moving wings</span></div>
    <p>Front and rear wings now switch between a low-drag <b>Straight Mode</b> and a high-grip <b>Corner Mode</b>.
    DRS is gone; drivers get a <b>Boost</b> button and an <b>Overtake Mode</b> instead.</p></div>
  <div class="chg"><div class="i">⚖️</div><h4>Lighter cars</h4>
    <div class="ba"><span class="b">800 kg</span>→<span class="a">768 kg</span></div>
    <p>The minimum weight dropped for the first time in years, helped by smaller cars and the simpler engine.</p></div>
  <div class="chg"><div class="i">📐</div><h4>Smaller cars, less downforce</h4>
    <div class="ba"><span class="b">Bigger</span>→<span class="a">Shorter, narrower</span></div>
    <p>A shorter wheelbase, a floor 100 mm narrower, and the underfloor tunnels removed. Roughly <b>30% less
    downforce</b> and <b>55% less drag</b>: less grip in corners, more speed on straights.</p></div>
  <div class="chg"><div class="i">🛞</div><h4>Narrower tyres</h4>
    <div class="ba"><span class="b">Wider</span>→<span class="a">25–30 mm slimmer</span></div>
    <p>Fronts are 25 mm narrower and rears 30 mm narrower, so there is less rubber touching the track. That changes
    how tyres heat up, grip and wear: the raw material of every strategy.</p></div>
  <div class="chg"><div class="i">🏁</div><h4>A bigger, newer grid</h4>
    <div class="ba"><span class="b">10 teams</span>→<span class="a">11 teams</span></div>
    <p><b>Cadillac</b> joined as an all-new team (with Ferrari engines), <b>Audi</b> took over Sauber, <b>Honda</b>
    returned with Aston Martin, and Red Bull now builds its own engine with Ford.</p></div>
</div>
""", unsafe_allow_html=True)
st.markdown("**Why this matters for strategy.** A race strategy is built on knowing how fast each tyre is, how quickly it "
            "wears and what a pit stop costs. New cars, new tyres and new energy rules mean all three had to be "
            "relearned from scratch, by the teams and by any model trained on earlier seasons.")

# ================================================================ B. measured on track
st.markdown('<div class="sec">PART B</div>', unsafe_allow_html=True)
st.header("What actually changed on track")
st.markdown("Measured from the timing data. To compare fairly, lap times use only tracks raced in **both** 2025 and 2026.")


@st.cache_data(show_spinner=False)
def on_track():
    laps, races, status = lib.load("laps"), lib.load("races"), lib.load("race_status")
    clean = laps[laps.is_clean].merge(races[["season", "round", "circuit"]], on=["season", "round"])
    med = clean.groupby(["season", "circuit"]).lap_time_s.median().unstack(0)
    pace = (med[2026] - med[2025]).dropna() if {2025, 2026} <= set(med.columns) else pd.Series(dtype=float)
    pct = ((med[2026] / med[2025] - 1) * 100).dropna() if len(pace) else pd.Series(dtype=float)
    stops = (laps.groupby(["season", "round", "driver"]).pit_in.sum().groupby("season").mean())
    neutral = (status.groupby(["season", "round"]).agg(sc=("sc", "any"), vsc=("vsc", "any")).groupby("season").mean())
    return pace, pct, stops, neutral


pace, pct, stops_by_season, neutral = on_track()
c1, c2, c3 = st.columns(3)
if len(pace):
    c1.metric("Lap time at the same tracks, 2026 vs 2025", f"{pace.median():+.2f} s per lap",
              f"{pct.median():+.1f}% · {len(pace)} tracks", delta_color="off",
              help="Median racing lap at each track raced in both years. + means 2026 was slower.")
else:
    c1.metric("Lap time at the same tracks", "n/a")
if {2025, 2026} <= set(stops_by_season.index):
    c2.metric("Pit stops per driver per race", f"{stops_by_season[2026]:.2f}",
              f"{stops_by_season[2026] - stops_by_season[2025]:+.2f} vs 2025", delta_color="off")
if {2025, 2026} <= set(neutral.index):
    c3.metric("Races with a Safety Car", f"{neutral.loc[2026, 'sc']:.0%}",
              f"{(neutral.loc[2026, 'sc'] - neutral.loc[2025, 'sc']) * 100:+.0f} pts vs 2025", delta_color="off")

by_season = pd.DataFrame({
    "Pit stops per driver": stops_by_season.round(2),
    "Races with a Safety Car": neutral.sc.map("{:.0%}".format) if not neutral.empty else None,
    "Races with a VSC": neutral.vsc.map("{:.0%}".format) if not neutral.empty else None,
})
by_season.index.name = "Season"
st.dataframe(by_season, width="stretch")
if len(pace):
    with st.expander("Lap time change at each track"):
        t = pd.DataFrame({"Change (s per lap)": pace.round(2), "Change (%)": pct.round(1)}).sort_values("Change (s per lap)")
        st.dataframe(t, width="stretch")
lib.howto("lap times include fuel, weather and track evolution, so treat them as a rough guide. The point is direction "
          "and size: the cars changed enough that every number a strategist relies on moved.")

# ================================================================ C. models
st.markdown('<div class="sec">PART C</div>', unsafe_allow_html=True)
st.header("Did the old prediction models still work?")
st.markdown(
    "I trained a machine-learning model to predict lap times from 2022–2025 races, then tested it in two ways: on "
    "old races it had never seen, and on 2026 races. **Skill** = how much better it was than a simple guess "
    "(the race's typical lap time). 0% means no better than guessing.\n\n"
    "*Think of a weather forecaster who moves to a new city. Their experience still helps a little, but their "
    "forecasts get noticeably worse until they learn the new climate.*")

fig = go.Figure(go.Bar(
    x=["Old races (2022–25)", "New-rules races (2026)"], y=[F["skill_within"], F["skill_2026"]],
    marker=dict(color=[lib.SERIES[0], lib.COMPOUND_COLORS["SOFT"]], cornerradius=6),
    text=[f"{F['skill_within']:.0%}", f"{F['skill_2026']:.0%}"], textposition="outside", cliponaxis=False,
    hovertemplate="%{x}: %{y:.0%} better than guessing<extra></extra>", width=0.5))
fig.update_yaxes(tickformat=".0%", range=[0, max(F["skill_within"], F["skill_2026"]) * 1.3])
c1, c2 = st.columns([3, 2])
with c1:
    st.plotly_chart(lib.style(fig, 320, None, "Better than a simple guess"), width="stretch")
with c2:
    st.markdown(f'<div class="no"><b>Verdict: the old knowledge only partly carried over.</b><br>'
                f'Skill fell by <b>{(F["skill_within"] - F["skill_2026"]) * 100:.0f} points</b>. Race by race, the typical '
                f'skill halved ({F["race_skill_2025"]:.2f} → {F["race_skill_2026"]:.2f}).</div>', unsafe_allow_html=True)
    st.markdown(f"- **No catch-up during the season:** skill didn't improve as more 2026 races happened "
                f"(correlation {F['adapt_rho']:.2f}, p = {F['adapt_p']:.2f}).\n"
                "- **More 2026 data didn't fix it:** giving 2026 laps five times more weight changed nothing.")

tr = lib.DATA / "transfer_by_race.csv"
if tr.exists():
    t = pd.read_csv(tr)
    fig = go.Figure()
    for i, season in enumerate(sorted(t.season.unique())):
        d = t[t.season == season].sort_values("round")
        fig.add_trace(go.Scatter(x=d["round"], y=d.skill, mode="lines+markers", name=str(season),
                                 line=dict(width=2, color=lib.SERIES[i % 3]), marker=dict(size=8), customdata=d[["circuit"]],
                                 hovertemplate="%{customdata[0]}<br>round %{x}: skill %{y:.0%}<extra>" + str(season) + "</extra>"))
    fig.add_hline(y=0, line_color="#b5b5b5", line_width=1)
    fig.update_yaxes(tickformat=".0%")
    st.plotly_chart(lib.style(fig, 320, "Round", "Skill vs a simple guess", legend_right=True), width="stretch")
    lib.howto("each dot is one race. If the model were adapting to the new rules, the 2026 line would climb through "
              "the season. It doesn't.")

# ================================================================ D. tyres
st.markdown('<div class="sec">PART D</div>', unsafe_allow_html=True)
st.header("Did tyres really start lasting longer?")
deg = lib.load("race_deg")
st.markdown(
    "**Tyre wear** = how many seconds slower a tyre gets with each lap it's used (lower = lasts longer). Averaged over "
    "all races, the soft tyre seems to wear about **half as fast** in 2026. But the 2026 calendar has different tracks, "
    "and Pirelli brought different tyres to some of them, so a plain average compares apples with oranges. The fair "
    "test is **the same track in both years**.")

c1, c2 = st.columns(2)
with c1:
    st.markdown("**The misleading view: average over all races**")
    pooled = deg.groupby(["season", "compound"]).deg_s_per_lap.median().reset_index()
    fig = go.Figure()
    for c in lib.DRY:
        d = pooled[pooled.compound == c]
        fig.add_trace(go.Scatter(x=d.season, y=d.deg_s_per_lap, name=c.title(), mode="lines+markers",
                                 line=dict(width=2, color=lib.COMPOUND_COLORS[c]), marker=dict(size=8),
                                 hovertemplate="%{x}: %{y:.3f} s/lap<extra>" + c.title() + "</extra>"))
    fig.update_xaxes(dtick=1)
    st.plotly_chart(lib.style(fig, 320, None, "Typical wear (s/lap)"), width="stretch")
with c2:
    st.markdown("**The fair test: same track, 2025 vs 2026**")
    comp = st.radio("Tyre", lib.DRY, index=0, horizontal=True, format_func=str.title)
    d = deg[(deg.compound == comp) & deg.season.isin([2025, 2026])]
    paired = d.pivot_table(index="circuit", columns="season", values="deg_s_per_lap").dropna()
    if len(paired) >= 3:
        paired = paired.sort_values(2025)
        fig = go.Figure()
        for circ, r in paired.iterrows():
            fig.add_trace(go.Scatter(x=[r[2025], r[2026]], y=[circ, circ], mode="lines",
                                     line=dict(color="#c9c9c9", width=2), showlegend=False, hoverinfo="skip"))
        for i, season in enumerate([2025, 2026]):
            fig.add_trace(go.Scatter(x=paired[season], y=paired.index, mode="markers", name=str(season),
                                     marker=dict(size=10, color=lib.SERIES[i], line=dict(color="white", width=2)),
                                     hovertemplate="%{y}: %{x:.3f} s/lap<extra>" + str(season) + "</extra>"))
        st.plotly_chart(lib.style(fig, max(320, 26 * len(paired) + 90), "Wear (s/lap)", legend_right=True), width="stretch")
    else:
        st.info(f"Only {len(paired)} track(s) had enough laps on the {comp.lower()} in both 2025 and 2026 for a fair "
                "comparison, too few to test. In 2026 this tyre was often used for short stints only.")

if len(paired) >= 3:
    p = wilcoxon(paired[2025], paired[2026]).pvalue
    change = (paired[2026] - paired[2025]).median()
    faster = int((paired[2026] < paired[2025]).sum())
    box = "ok" if p >= 0.05 else "no"
    verdict = ("no reliable change: it's the mix of tracks, not the tyres" if p >= 0.05
               else "a real change at the same tracks")
    st.markdown(f'<div class="{box}"><b>Verdict for the {comp.lower()}: {verdict}.</b><br>'
                f'At the {len(paired)} tracks raced on this tyre in both years, wear went down at {faster} and up at '
                f'{len(paired) - faster}; typical change {change:+.3f} s/lap. Statistical test: p = {p:.2f} '
                f'(below 0.05 would mean a real change).</div>', unsafe_allow_html=True)
lib.howto("left: the averages that make headlines. Right: each row is one track; if tyres truly lasted longer, the "
          "2026 dot would sit left of the 2025 dot on almost every row. Statisticians call the gap between the two "
          "views a <i>composition effect</i>.")

with st.expander("Sources for the rule changes"):
    st.markdown(
        "- Formula 1: [The beginner's guide to the 2026 regulations](https://www.formula1.com/en/latest/article/the-beginner%27s-guide-to-the-2026-regulations.6j0tS0hrHG2T01tpmK6XYz)\n"
        "- Formula 1: [12 rule changes you need to know in 2026](https://www.formula1.com/en/latest/article/from-smaller-cars-to-a-bigger-budget-cap-12-rule-changes-you-need-to-know-about-in.56uUTFhB0z5j3iZfhC0rGP)\n"
        "- Crash.net: [F1 2026 regulations explained](https://www.crash.net/f1/news/1050183/1/f1-2026-regulations-changes-aero-chassis-engine)\n"
        "- Pirelli: [F1 2026: what's changing on track](https://www.pirelli.com/global/en-ww/race/racingspot/formula-1/new-2026-f1-rules-187730/)\n"
        "- Measured results on this page come from the project's own analysis of FastF1 timing data.")
