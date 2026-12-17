"""F1 2026 Strategy Shift: home page.  Run from the repo root:  streamlit run app/Home.py"""
import lib
import streamlit as st

lib.page_setup("Home")
F = lib.FINDINGS

# ---------------------------------------------------------------- numbers computed from the exported data
races, laps, dec, stops = lib.load("races"), lib.load("laps"), lib.load("decisions"), lib.load("stops")
n_races = len(races)
n_seasons = races.season.nunique()
n_clean = int(laps.is_clean.sum()) if "is_clean" in laps else 0
n_calls = len(dec)
n_stops = int((~stops.forced).sum()) if "forced" in stops else len(stops)
km = float((races.race_laps * races.length_km).sum()) if "length_km" in races else 0.0

st.markdown("""
<style>
.hhero{position:relative;border-radius:18px;overflow:hidden;padding:34px 36px 26px;margin-bottom:18px;
  background:radial-gradient(1200px 400px at 85% 120%,#3a0d12 0%,rgba(21,21,30,0) 60%),linear-gradient(135deg,#15151e 0%,#1d1f2b 100%)}
.hhero:before{content:"";position:absolute;top:0;left:0;right:0;height:10px;
  background:repeating-conic-gradient(#fff 0 25%,#15151e 0 50%) 0 0/20px 20px;opacity:.9}
.hhero .tag{display:inline-block;background:#ec4647;color:#fff;font-weight:800;font-size:.75rem;letter-spacing:.1em;
  padding:4px 10px;border-radius:4px;margin-top:8px}
.hhero .ht{color:#fff;font-weight:800;font-size:3rem;line-height:1.05;margin:14px 0 10px;padding:0;max-width:58%}
.hhero .ht span{color:#ec4647}
.hhero p.sub{color:#c9ced6;font-size:1.12rem;max-width:52%;margin:0 0 20px}
.hhero img{position:absolute;right:10px;top:56px;width:48%;max-width:640px;filter:drop-shadow(0 12px 18px rgba(0,0,0,.45))}
.cta{display:inline-block;padding:11px 20px;border-radius:10px;font-weight:800;text-decoration:none!important;margin:0 10px 10px 0;
  transition:transform .12s ease, box-shadow .12s ease}
.cta.primary{background:#ec4647;color:#fff!important}
.cta.ghost{border:2px solid #5b6170;color:#fff!important}
.cta:hover{transform:translateY(-2px);box-shadow:0 6px 16px rgba(0,0,0,.35)}
.hstats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:18px}
.hstat{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.08);border-radius:12px;padding:12px 14px}
.hstat .v{color:#fff;font-size:1.7rem;font-weight:800;line-height:1.1}
.hstat .k{color:#aab1bd;font-size:.85rem;margin-top:2px}
@media (max-width:1000px){.hhero .ht,.hhero p.sub{max-width:100%}.hhero img{position:static;width:100%;margin:8px 0}
  .hstats{grid-template-columns:repeat(2,1fr)}}
.sec{font-size:.8rem;font-weight:800;letter-spacing:.12em;color:#ec4647;margin:26px 0 2px}
.sech{font-size:1.7rem;font-weight:800;margin:0 0 12px;color:#191919}
.story{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
.scard{background:#fff;border:1px solid #e6e8ec;border-radius:16px;padding:18px 20px;box-shadow:0 2px 6px rgba(0,0,0,.04)}
.scard .n{display:inline-flex;align-items:center;justify-content:center;width:34px;height:34px;border-radius:50%;
  background:#15151e;color:#fff;font-weight:800;margin-bottom:8px}
.scard h4{margin:4px 0 6px;font-size:1.15rem}
.scard .big{font-size:2rem;font-weight:800;color:#191919;margin:6px 0}
.scard .big .arrow{color:#ec4647}
.scard p{color:#444;margin:0;font-size:.97rem}
.find{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
.fcard{border-radius:14px;padding:16px 18px;background:#f7f8fa;border-top:5px solid #257de0}
.fcard .v{font-size:1.8rem;font-weight:800;color:#191919}
.fcard .k{font-weight:700;margin-top:2px}
.fcard .d{color:#555;font-size:.9rem;margin-top:4px}
.spot{display:flex;gap:22px;align-items:center;background:#15151e;border-radius:16px;padding:22px 26px;color:#e8eaef}
.spot .lab{font-size:.78rem;font-weight:800;letter-spacing:.12em;color:#f2a600}
.spot h3{color:#fff;margin:4px 0 6px}
.spot .num{font-size:3rem;font-weight:800;color:#ec4647;white-space:nowrap;line-height:1}
.spot .num small{display:block;font-size:.85rem;color:#aab1bd;font-weight:600}
.spot a{color:#f2a600!important;font-weight:700}
.nav{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
a.ncard{display:block;text-decoration:none!important;color:#191919!important;background:#fff;border:1px solid #e6e8ec;
  border-radius:16px;padding:18px 20px;transition:transform .12s ease, box-shadow .12s ease, border-color .12s}
a.ncard:hover{transform:translateY(-3px);box-shadow:0 10px 22px rgba(0,0,0,.08);border-color:#ec4647}
a.ncard .i{font-size:1.8rem}
a.ncard .t{font-weight:800;font-size:1.1rem;margin:6px 0 4px}
a.ncard .b{color:#555;font-size:.93rem}
a.ncard .go{color:#ec4647;font-weight:800;font-size:.9rem;margin-top:10px}
@media (max-width:1000px){.story,.find,.nav{grid-template-columns:1fr}.spot{flex-direction:column;align-items:flex-start}}
.ncard.newbie{display:flex;align-items:center;gap:18px;margin:6px 0 14px;border-left:6px solid #ec4647}
.ncard.newbie .go{margin-left:auto;white-space:nowrap}
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------- hero
st.markdown(f"""
<div class="hhero">
  <span class="tag">F1 STRATEGY · 2022–2026</span>
  <div class="ht" role="heading" aria-level="1">Did the rulebook <span>break the model?</span></div>
  <p class="sub">In 2026 Formula 1 tore up its car rules. I tested whether strategy models built on the old cars still
  work, then built my own strategy engine and graded every 2026 pit-wall call.</p>
  <a class="cta primary" href="Strategy_Simulator" target="_self">▶ Be the strategist</a>
  <a class="cta ghost" href="Strategy_Grades" target="_self">📝 See the report card</a>
  <a class="cta ghost" href="Start_Here" target="_self">🏁 New to F1? Start here</a>
  <img src="{lib.svg_data_uri('car.svg')}" alt="race car illustration">
  <div class="hstats">
    <div class="hstat"><div class="v">{n_races}</div><div class="k">dry races analysed ({n_seasons} seasons)</div></div>
    <div class="hstat"><div class="v">{n_clean:,}</div><div class="k">racing laps studied</div></div>
    <div class="hstat"><div class="v">{km:,.0f} km</div><div class="k">of Grand Prix racing</div></div>
    <div class="hstat"><div class="v">{n_calls:,}</div><div class="k">2026 pit-wall calls graded</div></div>
  </div>
</div>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------- story
st.markdown('<div class="sec">THE STORY</div><div class="sech">Three laps to the answer</div>', unsafe_allow_html=True)
st.markdown(f"""
<div class="story">
  <div class="scard"><span class="n">1</span><h4>The rules changed</h4>
    <div class="big">2026</div>
    <p>New cars, new engines, new tyres. Teams had to relearn how races unfold, and so did every computer model
    trained on earlier seasons.</p></div>
  <div class="scard"><span class="n">2</span><h4>Old models got worse</h4>
    <div class="big">{F['skill_within']:.0%} <span class="arrow">→</span> {F['skill_2026']:.0%}</div>
    <p>A lap-time model beat a simple guess by {F['skill_within']:.0%} on old races but only {F['skill_2026']:.0%} in 2026,
    and never caught up. The famous "tyres last longer now" story turned out to be mostly an illusion.</p></div>
  <div class="scard"><span class="n">3</span><h4>So I built a strategy brain</h4>
    <div class="big">{lib.chip('SOFT')}{lib.chip('MEDIUM')}{lib.chip('HARD')}</div>
    <p>It knows what a pit stop costs, how likely a Safety Car is and how fast each tyre wears, then picks the best
    plan and grades every real 2026 call.</p></div>
</div>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------- findings
st.markdown('<div class="sec">HEADLINE RESULTS</div><div class="sech">What I found</div>', unsafe_allow_html=True)
st.markdown(f"""
<div class="find">
  <div class="fcard" style="border-top-color:#ec4647"><div class="v">−{(F['skill_within'] - F['skill_2026']) * 100:.0f} pts</div>
    <div class="k">Prediction skill lost</div><div class="d">Models trained on 2022–25 fell from {F['skill_within']:.0%} to {F['skill_2026']:.0%} on 2026 races.</div></div>
  <div class="fcard" style="border-top-color:#f2a600"><div class="v">Not really</div>
    <div class="k">Did tyres change?</div><div class="d">Average wear halved, but at the same tracks there's no real change (p = {F['soft_paired_p']:.2f}).</div></div>
  <div class="fcard" style="border-top-color:#257de0"><div class="v">{F['neutralised_share']:.0%}</div>
    <div class="k">Races with a Safety Car or VSC</div><div class="d">Three in four races get interrupted, so strategy must plan for the unexpected.</div></div>
  <div class="fcard" style="border-top-color:#00b894"><div class="v">{n_stops:,}</div>
    <div class="k">2026 pit stops graded A–F</div><div class="d">Using only what each team knew at the moment, with no hindsight.</div></div>
</div>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------- spotlight
st.markdown('<div class="sec">SPOTLIGHT</div><div class="sech">The call everyone argued about</div>', unsafe_allow_html=True)
st.markdown("""
<div class="spot">
  <div class="num">≈10 s<small>lost per car</small></div>
  <div><div class="lab">MELBOURNE 2026 · FERRARI</div>
    <h3>Staying out under the Virtual Safety Car</h3>
    Mercedes pitted under the first VSC; Ferrari kept both cars out, and stayed out again under the second.
    Without being told anything about the race, the grader ranked that second VSC as the costliest individual
    missed Safety Car chance of 2026, worth about 10 seconds per car.
    Ferrari's reasons were tyre management and track position, which the model can't see.
    <br><a href="Strategy_Grades" target="_self">Replay it in the report card →</a></div>
</div>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------- explore
st.markdown('<div class="sec">EXPLORE</div><div class="sech">Pick a page</div>', unsafe_allow_html=True)
st.markdown('<div class="newwrap"><a class="ncard newbie" href="Start_Here" target="_self"><div class="i">🏁</div><div>'
            '<div class="t">New to F1? Start here: F1 in 5 minutes</div>'
            '<div class="b">Never watched a race? Tyres, pit stops and Safety Cars explained simply, before you explore.</div>'
            '</div><div class="go">Open →</div></a></div>', unsafe_allow_html=True)
cards = [
    ("Strategy_Simulator", "🎲", "Strategy simulator", "Be the strategist: test tyre plans over thousands of virtual races."),
    ("Strategy_Grades", "📝", "Strategy report card", "Every 2026 pit-wall call graded A to F, with race replays."),
    ("Race_Explorer", "🏎️", "Race explorer", "Replay any race: results, tyre choices, lap times, Safety Cars."),
    ("2026_Shift", "📉", "The 2026 shift", "Did old models still work? Did tyres really change?"),
    ("Tyre_Lab", "🛞", "Tyre lab", "How fast each tyre is when new, and how quickly it wears out."),
    ("Model_Card", "🔍", "How it works", "Methods, checks and limitations, for the curious."),
]
st.markdown('<div class="nav">' + "".join(
    f'<a class="ncard" href="{href}" target="_self"><div class="i">{ico}</div><div class="t">{t}</div>'
    f'<div class="b">{b}</div><div class="go">Open →</div></a>' for href, ico, t, b in cards) + "</div>",
    unsafe_allow_html=True)

st.markdown(" ")
lib.checker()
st.caption("New to F1? Open **Start here** for a 5-minute guide and a glossary of every term. Unofficial fan project, not associated with "
           "Formula 1. Timing data via FastF1; Formula 1 data © Formula One World Championship Ltd. "
           "Built by Sricharan Chaganty · github.com/chaganty18/f1-2026-strategy-shift")
