"""Shared loaders, colours and chart helpers for the Streamlit app."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np                                   # noqa: E402
import pandas as pd                                  # noqa: E402
import plotly.graph_objects as go                    # noqa: E402
import streamlit as st                               # noqa: E402

from src.simulator.monte_carlo import SafetyCarModel  # noqa: E402
from src.simulator.race import DRY, TyreModel         # noqa: E402

DATA = Path(__file__).resolve().parent / "data"

# Tyre colours follow the Pirelli convention (soft red, medium yellow); hard is blue
# because white is invisible on a light page. Validated for colour-blind separation on white.
COMPOUND_COLORS = {"SOFT": "#ec4647", "MEDIUM": "#f2a600", "HARD": "#257de0"}
OTHER_COLOR = "#9c9c9c"                               # intermediate / wet / unknown
SERIES = ["#257de0", "#f47230", "#00b894"]             # up to 3 compared series (validated all-pairs)
TEXT = "#191919"
TEXT2 = "#666666"
GRID = "#ececec"
NEUTRAL_FILL = "rgba(110,110,110,0.12)"
STATE_NAME = {0: "green", 1: "SC", 2: "VSC"}

# Headline results from the notebooks (kept here so every page quotes the same numbers)
FINDINGS = {
    "skill_within": 0.31, "skill_2026": 0.18,
    "race_skill_2025": 0.36, "race_skill_2026": 0.18,
    "adapt_rho": -0.04, "adapt_p": 0.86,
    "soft_pooled_2025": 0.062, "soft_pooled_2026": 0.030, "soft_paired_p": 0.63,
    "neutralised_share": 0.75,
}


@st.cache_data(show_spinner=False)
def load(name: str) -> pd.DataFrame:
    p = DATA / f"{name}.parquet"
    return pd.read_parquet(p) if p.exists() else pd.DataFrame()


@st.cache_data(show_spinner=False)
def load_max_stint() -> dict:
    p = DATA / "max_stint.json"
    return json.loads(p.read_text()) if p.exists() else {}


def require_data():
    if not (DATA / "races.parquet").exists():
        st.error("No app data found. From the repo root run `python -m src.export_app_data`.")
        st.stop()


def page_setup(title: str, icon: str = "🏁"):
    st.set_page_config(page_title=f"{title} · F1 2026 Strategy Shift", page_icon=icon, layout="wide")
    style_page()
    require_data()


def pick_race(key: str, seasons=None, default=None) -> pd.Series:
    """Season + race selectors. default = (season, circuit)."""
    races = load("races")
    if seasons is not None:
        races = races[races.season.isin(seasons)]
    opts = sorted(races.season.unique(), reverse=True)
    s_idx = opts.index(default[0]) if default and default[0] in opts else 0
    c1, c2 = st.columns([1, 3])
    season = c1.selectbox("Season", opts, index=s_idx, key=f"{key}_season")
    rs = races[races.season == season].sort_values("round").reset_index(drop=True)
    labels = [f"R{r:02d} · {c} · {n} laps" for r, c, n in zip(rs["round"], rs.circuit, rs.race_laps)]
    r_idx = 0
    if default and default[0] == season and default[1] in set(rs.circuit):
        r_idx = int(rs.index[rs.circuit == default[1]][0])
    i = c2.selectbox("Race", range(len(rs)), format_func=lambda j: labels[j], index=r_idx, key=f"{key}_race")
    return rs.iloc[i]


def tyre_model_for(season: int, rnd: int) -> TyreModel | None:
    m = load("tyre_models")
    m = m[(m.season == season) & (m["round"] == rnd)]
    if m.empty:
        return None
    r = m.iloc[0]
    return TyreModel(float(r.base_lap_s), float(r.fuel_s_per_lap),
                     {c: float(r[f"offset_{c}"]) for c in DRY}, {c: float(r[f"deg_{c}"]) for c in DRY})


def sc_model_for(circuit: str) -> SafetyCarModel:
    m = load("sc_models")
    m = m[m.circuit == circuit]
    if m.empty:
        return SafetyCarModel(0.13, 0.01, 0.004, 0.007)
    r = m.iloc[0]
    return SafetyCarModel(*(float(r[f]) for f in ("p_lap1_sc", "p_lap1_vsc", "sc_rate", "vsc_rate",
                                                  "sc_mean_laps", "vsc_mean_laps")))


def pit_loss_for(circuit: str) -> float:
    p = load("pit_loss")
    row = p[p.circuit == circuit]
    return float(row.green_loss_s.iloc[0]) if not row.empty else float(p.green_loss_s.median())


def style(fig: go.Figure, height: int = 380, x: str | None = None, y: str | None = None,
          legend_right: bool = False) -> go.Figure:
    """Shared, recessive chart styling. legend_right leaves the top-left free for SC/VSC labels."""
    fig.update_layout(
        template="plotly_white", height=height, margin=dict(l=8, r=8, t=36, b=8),
        font=dict(family="Inter, Segoe UI, system-ui, sans-serif", size=13, color=TEXT),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, x=0, title_text=""),
        hoverlabel=dict(bgcolor="white", font_color=TEXT), bargap=0.25,
    )
    if legend_right:
        fig.update_layout(legend=dict(x=1, xanchor="right"))
    fig.update_xaxes(title_text=x, gridcolor=GRID, zeroline=False, linecolor="#cfcfcf",
                     title_font_color=TEXT2, tickfont_color=TEXT2)
    fig.update_yaxes(title_text=y, gridcolor=GRID, zeroline=False, linecolor="#cfcfcf",
                     title_font_color=TEXT2, tickfont_color=TEXT2)
    return fig


def neutral_periods(status: pd.DataFrame) -> list[tuple[int, int, str]]:
    """[(first_lap, last_lap, 'SC'|'VSC'), ...] from a race's mart_race_status rows."""
    s = status.sort_values("lap_number")
    kind = np.where(s.sc, "SC", np.where(s.vsc, "VSC", ""))
    out, start, cur = [], None, ""
    for lap, k in zip(s.lap_number, kind):
        if k != cur:
            if cur:
                out.append((start, prev, cur))
            start, cur = lap, k
        prev = lap
    if cur:
        out.append((start, prev, cur))
    return out


def shade_neutral(fig: go.Figure, status: pd.DataFrame, above: bool = False):
    """Grey bands on SC/VSC laps, labelled just above the plot. above=True draws over opaque bars."""
    for a, b, k in neutral_periods(status):
        fig.add_vrect(x0=a - 0.5, x1=b + 0.5, line_width=0, layer="above" if above else "below",
                      fillcolor="rgba(60,60,60,0.22)" if above else NEUTRAL_FILL)
        fig.add_annotation(x=(a + b) / 2, y=1, yref="paper", yanchor="bottom", text=k, showarrow=False,
                           font=dict(size=11, color=TEXT2))


def race_status(season: int, rnd: int) -> pd.DataFrame:
    s = load("race_status")
    return s[(s.season == season) & (s["round"] == rnd)]


def compound_short(c) -> str:
    return {"SOFT": "S", "MEDIUM": "M", "HARD": "H", "INTERMEDIATE": "I", "WET": "W"}.get(c, "?")


# ================================================================ look & feel, plain language

ASSETS = Path(__file__).resolve().parent / "assets"

# Approximate team colours, used only for small identity stripes on driver cards (not in charts).
# Edit freely; unknown teams fall back to grey.
TEAM_COLORS = {
    "Red Bull Racing": "#3671C6", "Ferrari": "#E8002D", "Mercedes": "#27F4D2", "McLaren": "#FF8000",
    "Aston Martin": "#229971", "Alpine": "#0093CC", "Williams": "#64C4FF", "Racing Bulls": "#6692FF",
    "RB": "#6692FF", "AlphaTauri": "#5E8FAA", "Haas F1 Team": "#B6BABD", "Kick Sauber": "#52E252",
    "Alfa Romeo": "#C92D4B", "Audi": "#8C8F94", "Cadillac": "#6E6E6E",
}
TYRE_NAMES = {"SOFT": "Soft", "MEDIUM": "Medium", "HARD": "Hard", "S": "Soft", "M": "Medium", "H": "Hard"}

GLOSSARY = {
    "Pit stop": "The car drives into the pit lane for fresh tyres. It costs about 20–30 seconds compared with staying on track.",
    "Tyre compounds": "Pirelli makes five dry tyres, from C1 (hardest) to C5 (softest), and brings three of them to each "
                      "race, labelled **Soft** (red), **Medium** (yellow) and **Hard** (white on TV, blue in this app). "
                      "Every car must use at least two different dry tyres in a dry race, so every driver stops at least once.",
    "Why use the soft?": "Most grip, so it's the fastest tyre for the first few laps, but it wears out quickly. Teams use it "
                         "for qualifying, for short stints, and late in a race (for example after a Safety Car) when a burst "
                         "of speed matters more than lasting long.",
    "Why use the medium?": "The all-rounder: good speed and a decent lifespan. It's a common starting tyre and a safe "
                           "choice when teams want flexibility.",
    "Why use the hard?": "Slowest when new but lasts the longest, so a car can run a long stint and stop fewer times. "
                         "Teams pick it for long final stints and on rough or hot tracks that wear tyres out fast.",
    "Why different tyres at each track": "Rough, high-speed tracks (like Silverstone) eat tyres, so Pirelli brings its "
                                         "hardest three (C1, C2, C3). Smooth street tracks (like Melbourne) are gentle, so "
                                         "it brings the softest three (C3, C4, C5). That's why a 'soft' at one race can be "
                                         "a 'hard' at another.",
    "Wet tyres": "Intermediates (green) for a damp track and full wets (blue) for heavy rain. This project leaves out "
                 "wet races, because changing weather makes tyre wear impossible to compare.",
    "Stint": "The laps a car does on one set of tyres, between pit stops.",
    "Tyre wear (degradation)": "Tyres get slower as they age. A wear of 0.05 s/lap means each lap is 0.05 s slower than the one before.",
    "Safety Car (SC)": "After a crash, a Safety Car leads the field at low speed. Everyone is slow, so a pit stop costs much less time.",
    "Virtual Safety Car (VSC)": "Like a Safety Car, but drivers just slow to a set speed. Pit stops are also cheaper.",
    "Strategy": "The plan for when to stop and which tyres to use, e.g. Soft for 21 laps → Medium for 24 → Soft for 21.",
    "Time lost (regret)": "How much slower a team's call was expected to be than the best call available at that moment, "
                          "judged with only what the team knew then.",
    "Simulation": "Re-running the race thousands of times on a computer with random Safety Cars, to see which plan holds up best.",
}

GRADE_COLORS = {"A": "#0a7d2c", "B": "#4c8c2b", "C": "#b07a00", "D": "#c4581a", "F": "#c62828", "-": "#888888"}
GRADE_WORDS = {"A": "spot on", "B": "good", "C": "OK", "D": "costly", "F": "very costly", "-": "not graded"}

CSS = """
<style>
.hero{position:relative;border-radius:14px;overflow:hidden;background:#15151e;padding:28px 32px 22px;margin-bottom:8px}
.hero:before{content:"";position:absolute;top:0;left:0;right:0;height:8px;
  background:repeating-conic-gradient(#fff 0 25%,#15151e 0 50%) 0 0/16px 16px;opacity:.9}
.hero h1{color:#fff;font-size:2.3rem;line-height:1.15;margin:10px 0 6px;padding:0}
.hero p{color:#c9ced6;font-size:1.05rem;max-width:52%;margin:0}
.hero{min-height:210px}
.hero .tag{display:inline-block;background:#ec4647;color:#fff;font-weight:700;font-size:.75rem;
  letter-spacing:.08em;padding:3px 9px;border-radius:4px;margin-top:6px}
.hero img{position:absolute;right:18px;bottom:6px;width:46%;max-width:560px;opacity:.97}
@media (max-width:900px){.hero img{position:static;width:100%;margin-top:12px}.hero p{max-width:100%}}
.plain{background:#f5f7fa;border-left:5px solid #ec4647;border-radius:8px;padding:12px 16px;margin:6px 0 14px;font-size:1.02rem}
.plain b.k{color:#ec4647;letter-spacing:.04em;font-size:.78rem;display:block;margin-bottom:2px}
.howto{color:#555;font-size:.9rem;margin:-6px 0 14px}
.chip{display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;border-radius:50%;
  background:#1d1f24;color:#fff;font-weight:800;font-size:.7rem;border:4px solid;vertical-align:middle;margin-right:4px}
.dcard{display:flex;align-items:center;gap:12px;background:#fff;border:1px solid #e6e8ec;border-radius:12px;
  padding:10px 14px;box-shadow:0 1px 2px rgba(0,0,0,.04)}
.dcard .stripe{width:6px;align-self:stretch;border-radius:4px}
.dcard .num{font-size:1.6rem;font-weight:800;color:#1d1f24;min-width:44px;text-align:center}
.dcard .code{font-size:1rem;font-weight:800;line-height:1.25}
.dcard .team{color:#666;font-size:.85rem}
.dcard .big{margin-left:auto;text-align:right;font-weight:800;font-size:1.1rem}
.dcard .big small{display:block;font-weight:500;color:#666;font-size:.75rem}
.badge{display:inline-block;min-width:26px;text-align:center;color:#fff;font-weight:800;border-radius:6px;padding:2px 7px}
.navcard{border:1px solid #e6e8ec;border-radius:12px;padding:14px 16px 6px;height:100%;background:#fff}
.navcard .ico{font-size:1.5rem}
.fact{background:#f5f7fa;border-radius:10px;padding:10px 14px}
.fact .fk{color:#666;font-size:.85rem}
.fact .fv{font-size:1.35rem;font-weight:800;color:#191919}
.pick{border:2px solid #ec4647;border-radius:14px;padding:16px 20px;background:#fff7f7;margin:6px 0 10px}
.pick .t{font-size:.8rem;font-weight:800;color:#ec4647;letter-spacing:.06em}
.pick .p{font-size:1.5rem;font-weight:800;margin:2px 0 4px}
.checker{height:8px;border-radius:2px;margin:18px 0;background:repeating-conic-gradient(#1d1f24 0 25%,#fff 0 50%) 0 0/16px 16px;opacity:.85}
</style>
"""


def svg_data_uri(name: str) -> str:
    import base64
    return "data:image/svg+xml;base64," + base64.b64encode((ASSETS / name).read_bytes()).decode()


def style_page():
    st.markdown(CSS, unsafe_allow_html=True)
    if (ASSETS / "car.svg").exists():
        try:
            st.logo(str(ASSETS / "car.svg"), size="large")
        except Exception:
            pass
    with st.sidebar.expander("📖 Jargon buster", expanded=False):
        for term, text in GLOSSARY.items():
            st.markdown(f"**{term}**: {text}")


def hero(title: str, subtitle: str, tag: str = "F1 · 2022–2026"):
    st.markdown(f'<div class="hero"><span class="tag">{tag}</span><h1>{title}</h1><p>{subtitle}</p>'
                f'<img src="{svg_data_uri("car.svg")}" alt="race car illustration"></div>', unsafe_allow_html=True)


def plain(text: str, label: str = "IN PLAIN ENGLISH"):
    st.markdown(f'<div class="plain"><b class="k">{label}</b>{text}</div>', unsafe_allow_html=True)


def howto(text: str):
    st.markdown(f'<div class="howto">👀 <b>How to read this:</b> {text}</div>', unsafe_allow_html=True)


def checker():
    st.markdown('<div class="checker"></div>', unsafe_allow_html=True)


def chip(compound: str) -> str:
    c = {"S": "SOFT", "M": "MEDIUM", "H": "HARD"}.get(compound, compound)
    return (f'<span class="chip" style="border-color:{COMPOUND_COLORS.get(c, OTHER_COLOR)}">'
            f'{compound_short(c)}</span>')


def tyre_legend() -> str:
    return " &nbsp; ".join(f"{chip(c)}{c.title()}" for c in DRY)


def badge(grade: str) -> str:
    return f'<span class="badge" style="background:{GRADE_COLORS.get(grade, "#888")}">{grade}</span>'


def driver_card(code: str, team: str, number=None, big: str = "", big_label: str = "", prefix: str = "") -> str:
    try:
        num = str(int(float(number)))
    except (TypeError, ValueError):
        num = ""
    name = full_name(code)
    title = f'{name} <span style="color:#888;font-weight:600;font-size:.85rem">{code}</span>' if name != code else code
    return (f'<div class="dcard"><div class="stripe" style="background:{TEAM_COLORS.get(team, "#9c9c9c")}"></div>'
            + (f'<div class="num">{prefix or num}</div>' if (prefix or num) else '') +
            f'<div><div class="code">{title}</div>'
            f'<div class="team">{team}{" · #" + num if prefix and num else ""}</div></div>'
            f'<div class="big">{big}<small>{big_label}</small></div></div>')


def plan_words(label: str) -> str:
    """'S21-M24-S21' -> 'Soft 21 laps → Medium 24 → Soft 21'."""
    parts = []
    for i, p in enumerate(str(label).split("-")):
        name, laps = TYRE_NAMES.get(p[:1], p[:1]), p[1:]
        parts.append(f"{name} {laps} laps" if i == 0 else f"{name} {laps}")
    return " → ".join(parts)


def change_words(change: str) -> str:
    """'M24->S' -> 'Medium (24 laps old) → Soft'."""
    try:
        old, new = str(change).split("->")
        return f"{TYRE_NAMES.get(old[:1], old[:1])} ({old[1:]} laps old) → {TYRE_NAMES.get(new[:1], new[:1])}"
    except ValueError:
        return str(change)


def option_words(text) -> str:
    """Grader's best option, in friendlier words."""
    if not isinstance(text, str):
        return ""
    t = text.replace("->", "→")
    for k, v in (("SOFT", "Soft"), ("MEDIUM", "Medium"), ("HARD", "Hard")):
        t = t.replace(k, v)
    return t.replace("stay out, no more stops", "stay out to the finish")


# ================================================================ names, race facts, strategy strips

@st.cache_data(show_spinner=False)
def _names() -> dict:
    d = load("drivers")
    return dict(zip(d.driver, d.full_name)) if not d.empty else {}


def full_name(code) -> str:
    return _names().get(code, str(code))


def name_with_code(code) -> str:
    n = full_name(code)
    return f"{n} ({code})" if n != code else str(code)


def race_facts(race: pd.Series, extra: list[tuple[str, str]] | None = None):
    """A strip of plain facts about the race: laps, track length, race distance (+ extras)."""
    facts = [("🔁 Laps", f"{int(race.race_laps)}")]
    if "length_km" in race and pd.notna(race.length_km):
        facts += [("📏 Track length", f"{race.length_km:.3f} km"),
                  ("🛣️ Race distance", f"{race.race_laps * race.length_km:.0f} km")]
    facts += extra or []
    cols = st.columns(len(facts))
    for col, (k, v) in zip(cols, facts):
        col.markdown(f'<div class="fact"><div class="fk">{k}</div><div class="fv">{v}</div></div>',
                     unsafe_allow_html=True)


def parse_plan(label: str) -> list[tuple[str, int]]:
    """'S21-M24-S21' -> [('SOFT', 21), ('MEDIUM', 24), ('SOFT', 21)]."""
    full = {"S": "SOFT", "M": "MEDIUM", "H": "HARD"}
    return [(full[p[0]], int(p[1:])) for p in str(label).split("-")]


def pit_laps_text(label: str) -> str:
    stints = parse_plan(label)
    laps = np.cumsum([n for _, n in stints])[:-1]
    if len(laps) == 0:
        return "no stops"
    return ("pit on lap " if len(laps) == 1 else "pit on laps ") + " and ".join(str(int(x)) for x in laps)


def strategy_strip(rows: list[tuple[str, str]], height_per_row: int = 52) -> go.Figure:
    """Horizontal tyre-plan bars. rows = [(row label, plan label), ...], first row drawn on top."""
    fig = go.Figure()
    seg = []
    for ylab, plan in rows:
        start = 1
        for comp, n in parse_plan(plan):
            seg.append((ylab, comp, start, n))
            start += n
    for comp in DRY:
        s = [x for x in seg if x[1] == comp]
        if not s:
            continue
        fig.add_trace(go.Bar(
            y=[x[0] for x in s], x=[x[3] for x in s], base=[x[2] - 0.5 for x in s], orientation="h",
            name=comp.title(), marker=dict(color=COMPOUND_COLORS[comp], line=dict(color="white", width=3), cornerradius=6),
            text=[f"{comp.title()} · {x[3]} laps" if x[3] >= 12 else f"{compound_short(comp)}{x[3]}" for x in s],
            textposition="inside", insidetextanchor="middle",
            textfont=dict(color="#191919" if comp == "MEDIUM" else "white", size=13),
            customdata=[[x[2], x[2] + x[3] - 1] for x in s],
            hovertemplate="%{y}<br>" + comp.title() + ": laps %{customdata[0]}–%{customdata[1]}<extra></extra>"))
    fig.update_yaxes(categoryorder="array", categoryarray=[r[0] for r in rows][::-1])
    fig.update_layout(barmode="overlay", showlegend=False)
    return style(fig, height_per_row * len(rows) + 70, "Lap")
