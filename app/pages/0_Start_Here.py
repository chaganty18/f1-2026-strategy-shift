import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import lib                                   # noqa: E402
import numpy as np                           # noqa: E402
import plotly.graph_objects as go            # noqa: E402
import streamlit as st                       # noqa: E402

lib.page_setup("Start here")

st.markdown("""
<style>
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:8px 0 6px}
.card{background:#fff;border:1px solid #e6e8ec;border-radius:14px;padding:16px 18px;box-shadow:0 2px 6px rgba(0,0,0,.03)}
.card .i{font-size:1.7rem}
.card h4{margin:6px 0 6px;font-size:1.08rem}
.card p{margin:0;color:#444;font-size:.95rem}
.tyre{border-radius:14px;padding:16px 18px;background:#fff;border:1px solid #e6e8ec;border-top:6px solid}
.tyre .name{display:flex;align-items:center;gap:10px;font-weight:800;font-size:1.15rem}
.ring{width:30px;height:30px;border-radius:50%;background:#1d1f24;border:6px solid;display:inline-block}
.bar{margin:8px 0 2px;font-size:.82rem;color:#555}
.track{height:9px;border-radius:5px;background:#eef0f3;overflow:hidden}
.fill{height:100%;border-radius:5px;background:#3a3f48}
.tyre p{margin:10px 0 0;color:#444;font-size:.93rem}
.step{display:flex;gap:14px;align-items:flex-start;margin:10px 0}
.step .n{flex:0 0 34px;height:34px;border-radius:50%;background:#ec4647;color:#fff;font-weight:800;
  display:flex;align-items:center;justify-content:center}
.step p{margin:4px 0 0;color:#444}
.sec{font-size:.8rem;font-weight:800;letter-spacing:.12em;color:#ec4647;margin:26px 0 0}
@media (max-width:1000px){.grid3{grid-template-columns:1fr}}
</style>
""", unsafe_allow_html=True)

st.title("🏁 Start here: F1 in 5 minutes")
lib.plain("Never watched a Formula 1 race? This page explains everything you need to enjoy the rest of the app: "
          "what a race is, why tyres matter so much, why drivers stop in the pits, and why a crash on the other side "
          "of the track can change who wins. No maths, no jargon.")

# ---------------------------------------------------------------- 1. the race
st.markdown('<div class="sec">1 · THE BASICS</div>', unsafe_allow_html=True)
st.header("What is a Formula 1 race?")
st.markdown("About twenty of the fastest racing cars in the world race each other around a track. The first car to "
            "finish the set number of laps wins. Simple, except for one twist: **the fastest car doesn't always win**. "
            "The team that makes the smartest decisions during the race often does.")
races = lib.load("races")
recent = races[races.season == races.season.max()]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Cars on the grid (2026)", "22", help="11 teams with 2 cars each.")
c2.metric("Typical race distance", f"{(recent.race_laps * recent.length_km).median():.0f} km",
          help="Median across the season's races in this app's data.")
c3.metric("Typical number of laps", f"{recent.race_laps.median():.0f}")
c4.metric("Typical race time", "~1.5 h")

# ---------------------------------------------------------------- 2. what decides a race
st.markdown('<div class="sec">2 · THE TWIST</div>', unsafe_allow_html=True)
st.header("Three things that decide a race")
st.markdown("""
<div class="grid3">
  <div class="card"><div class="i">🛞</div><h4>Tyres wear out</h4>
    <p>Every lap, a car's tyres lose grip and the car gets a little slower. After enough laps, worn tyres cost more
    time than it takes to change them.</p></div>
  <div class="card"><div class="i">🔧</div><h4>Pit stops cost time</h4>
    <p>To get fresh tyres, a driver turns into the pit lane, where the crew changes all four wheels in about
    2–3 seconds. Driving slowly through the pit lane means each stop costs about 20–30 seconds in total.</p></div>
  <div class="card"><div class="i">🚨</div><h4>Safety Cars appear at random</h4>
    <p>After a crash, a Safety Car slows everyone down. Because the whole field is slow, a pit stop suddenly costs far
    less. About 3 in 4 races have one, and nobody knows when.</p></div>
</div>
""", unsafe_allow_html=True)
st.markdown("**Strategy** is the plan that balances these three: when to stop, how many times, and which tyres to "
            "use. Teams have engineers whose whole job is making these calls in real time.")

# ---------------------------------------------------------------- 3. tyres
st.markdown('<div class="sec">3 · THE TYRES</div>', unsafe_allow_html=True)
st.header("Soft, medium and hard: why three tyres?")
st.markdown("Pirelli makes five dry-weather tyres, from **C1** (hardest) to **C5** (softest), and brings three of them "
            "to each race. Softer rubber grips the track better, so it's faster, but it also wears out sooner. "
            "Harder rubber is slower but lasts longer. Every car must use **at least two different** tyres in a dry "
            "race, so every driver has to stop at least once.")


def tyre_card(comp, colour, grip, life, text):
    return (f'<div class="tyre" style="border-top-color:{colour}">'
            f'<div class="name"><span class="ring" style="border-color:{colour}"></span>{comp}</div>'
            f'<div class="bar">Grip and speed</div><div class="track"><div class="fill" style="width:{grip}%"></div></div>'
            f'<div class="bar">How long it lasts</div><div class="track"><div class="fill" style="width:{life}%"></div></div>'
            f'<p>{text}</p></div>')


st.markdown('<div class="grid3">'
            + tyre_card("Soft", lib.COMPOUND_COLORS["SOFT"], 95, 35,
                        "<b>Why teams use it:</b> the fastest tyre for a short burst. Used in qualifying, for short "
                        "stints, and late in a race (often after a Safety Car) when fresh speed matters most.")
            + tyre_card("Medium", lib.COMPOUND_COLORS["MEDIUM"], 70, 65,
                        "<b>Why teams use it:</b> the all-rounder, with good speed and a decent lifespan. A common "
                        "starting tyre, and the flexible choice when teams aren't sure how the race will unfold.")
            + tyre_card("Hard", lib.COMPOUND_COLORS["HARD"], 45, 95,
                        "<b>Why teams use it:</b> slowest when new, but it lasts the longest, so a car can run a long "
                        "stint and stop fewer times. Popular on rough or hot tracks that eat tyres.")
            + "</div>", unsafe_allow_html=True)
st.caption("The bars are a simple guide, not measurements. On TV the hard tyre is white; this app shows it in blue so "
           "it stands out on a white page. Rain tyres also exist: intermediates (green) and full wets (blue); this "
           "project leaves out wet races.")

st.markdown("**Why the tyres change from track to track.** Rough, high-speed tracks like Silverstone eat tyres, so Pirelli "
            "brings its hardest three (C1, C2, C3). Smooth street tracks like Melbourne are gentle, so it brings the "
            "softest three (C3, C4, C5). That's why a 'soft' at one race can be the same rubber as a 'hard' at another.")

# the trade-off, from a real race's fitted tyre model
m = lib.load("tyre_models")
full = m.dropna(subset=["deg_SOFT", "deg_MEDIUM", "deg_HARD"])
full = full[~full.constrained] if (~full.constrained).any() else full
if not full.empty:
    r = full.sort_values(["season", "round"]).iloc[-1]
    age = np.arange(1, 36)
    fig = go.Figure()
    for c in lib.DRY:
        y = r[f"offset_{c}"] - r["offset_HARD"] + r[f"deg_{c}"] * age
        fig.add_trace(go.Scatter(x=age, y=y, mode="lines", name=c.title(), line=dict(width=3, color=lib.COMPOUND_COLORS[c]),
                                 hovertemplate="after %{x} laps: %{y:+.2f} s vs a new hard<extra>" + c.title() + "</extra>"))
    soft_gap = r["offset_SOFT"] - r["offset_HARD"]
    wear_gap = r["deg_SOFT"] - r["deg_HARD"]
    st.subheader("The trade-off in one picture")
    st.plotly_chart(lib.style(fig, 340, "How many laps the tyre has done", "Seconds per lap vs a brand-new hard",
                              legend_right=True), width="stretch")
    msg = (f"From the real tyre model for {r.circuit} {int(r.season)}. Lower is faster. Each line shows how much slower "
           f"a tyre gets as it ages.")
    if soft_gap < 0 and wear_gap > 0.005:
        msg += (f" A new soft starts {abs(soft_gap):.1f} s per lap quicker than a new hard, but wears faster; after about "
                f"{abs(soft_gap) / wear_gap:.0f} laps its advantage is gone. That crossing point is the heart of tyre strategy.")
    lib.howto(msg)

# ---------------------------------------------------------------- 4. strategies
st.markdown('<div class="sec">4 · STRATEGY</div>', unsafe_allow_html=True)
st.header("What a strategy looks like")
st.markdown("Here are two ways to race the same 57-lap race. Each bar is the whole race; each coloured block is one "
            "set of tyres; each white gap is a pit stop.")
st.plotly_chart(lib.strategy_strip([("One stop", "M25-H32"), ("Two stops", "S16-M22-S19")]), width="stretch")
st.markdown("- **One stop** spends less time in the pit lane (one stop instead of two), but the tyres get old and slow.\n"
            "- **Two stops** costs an extra 20–30 seconds in the pits, but the car runs on fresher, faster tyres.\n\n"
            "Which is better depends on how fast the tyres wear at that track, and on luck: if a Safety Car appears at "
            "the right moment, the second stop becomes cheap and two stops wins easily. The **Strategy simulator** lets "
            "you try this yourself.")

# ---------------------------------------------------------------- 5. 2026
st.markdown('<div class="sec">5 · WHY 2026 IS SPECIAL</div>', unsafe_allow_html=True)
st.header("The rules changed, so everyone had to relearn")
st.markdown("In 2026 F1 brought in brand-new cars: engines with about half their power from electricity, wings that move, "
            "smaller and lighter cars, and narrower tyres. Teams had a year of experience thrown out, and so did the "
            "computer models that predict how races will go. **This project measures how much that experience was "
            "still worth.** Full details are on **The 2026 shift** page.")

# ---------------------------------------------------------------- 6. this project
st.markdown('<div class="sec">6 · THIS PROJECT</div>', unsafe_allow_html=True)
st.header("What this app does, in three steps")
st.markdown("""
<div class="step"><div class="n">1</div><div><b>Measured what changed.</b>
  <p>Using timing data from every race lap since 2022, it tests whether the old patterns still hold in 2026.</p></div></div>
<div class="step"><div class="n">2</div><div><b>Built a strategy computer.</b>
  <p>It knows how fast each tyre wears, what a pit stop costs and how likely a Safety Car is, then finds the best plan.</p></div></div>
<div class="step"><div class="n">3</div><div><b>Graded every real decision.</b>
  <p>For every lap of 2026, it checks whether the team's choice (pit now, or stay out?) was the best one, using only
  what the team knew at that moment. No hindsight.</p></div></div>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------- 7. how to read the app
st.markdown('<div class="sec">7 · READING THE APP</div>', unsafe_allow_html=True)
st.header("How to read the charts")
st.markdown(
    f"- **Tyre colours:** {lib.tyre_legend()}\n"
    "- **Grey bands** on any chart mark Safety Car or Virtual Safety Car laps, the moments when pit stops are cheap.\n"
    "- **Grades** in the report card: "
    + " ".join(f"{lib.badge(g)}" for g in "ABCDF")
    + " from spot on to very costly, based on the seconds a call was expected to lose.\n"
    "- **Stuck on a word?** Every term used in the app is explained in the glossary below.",
    unsafe_allow_html=True)

# ---------------------------------------------------------------- 8. glossary
st.markdown('<div class="sec">8 · GLOSSARY</div>', unsafe_allow_html=True)
st.header("Words you'll see in this app")
st.markdown("Every term the app uses, in plain words. Come back here whenever something on another page isn't clear.")
cols = st.columns(2)
for i, (term, text) in enumerate(lib.GLOSSARY.items()):
    with cols[i % 2]:
        with st.container(border=True):
            st.markdown(f"**{term}**  \n{text}")

st.markdown(" ")
st.markdown("**Where to go next:** the **Race explorer** to replay a race, the **Strategy simulator** to be the "
            "strategist, or the **Strategy report card** to see how the real teams did.")
