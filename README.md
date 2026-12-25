# Did the Rulebook Break the Model?

**F1 race strategy analytics across the 2026 regulation change**

[![tests](https://github.com/chaganty18/f1-2026-strategy-shift/actions/workflows/tests.yml/badge.svg)](https://github.com/chaganty18/f1-2026-strategy-shift/actions/workflows/tests.yml)

[Live app](https://f1-2026-strategy.streamlit.app) · [Code](https://github.com/chaganty18/f1-2026-strategy-shift) · Python · SQL (DuckDB) · statsmodels · LightGBM · Streamlit

![The live app](reports/figures/app_home.png)

In 2026 Formula 1 rewrote its technical rules: roughly half the power now comes from the battery, the
wings move, the cars are smaller and lighter, and the tyres are narrower. Teams had to relearn how races
behave, and so does any model trained on earlier seasons.

This project uses every race lap from 2022 to 2026 to answer three questions:

1. **Do lap-time models trained on 2022–2025 still work in 2026?**
2. **Did tyre behaviour actually change, or does it only look that way?**
3. **Given what each team knew at the time, how good were their 2026 strategy calls?**

To answer the third question, I built a strategy engine (pit-loss model, Safety Car model, race
simulator, optimizer and Monte Carlo) and a grader that scores every lap's pit-wall decision without
hindsight. Everything is explorable in the [live app](https://f1-2026-strategy.streamlit.app).

---

## Key findings

### 1. Models trained on the old rules lost much of their skill, and did not recover

A LightGBM lap-time model trained on 2022–2025 was tested on held-out races from the same era and on
2026 races. Skill is the error reduction over a simple per-race baseline.

| Test set | Skill vs baseline |
|---|---|
| Held-out 2022–2025 races | **31%** |
| 2026 races | **18%** |

- Race by race, median skill halved: 0.36 in 2025, 0.18 in 2026.
- There was no recovery through the season (Spearman ρ = −0.04 between skill and round, p = 0.86).
- Up-weighting 2026 laps fivefold in training changed nothing.
- A model predicting absolute lap times did not beat the baseline in either era, so the model predicts
  lap time relative to each race's pace.

### 2. Tyres did not get more durable. The pooled data only made it look that way.

Pooled across all races, fuel-corrected soft-tyre wear appeared to halve in 2026 (0.062 → 0.030 s per
lap of tyre age). But the 2026 calendar and compound choices differ from 2025. Comparing each circuit
with itself, there is no significant change for any compound:

| Compound | Circuits | 2025 wear (s/lap) | 2026 wear (s/lap) | p (Wilcoxon) |
|---|---|---|---|---|
| Soft   | 5  | 0.055 | 0.057 | 0.63 |
| Medium | 17 | 0.046 | 0.055 | 0.31 |
| Hard   | 9  | 0.036 | 0.044 | 0.16 |

The result holds with a looser lap threshold (all p > 0.27). The apparent improvement is a
**composition effect**: in 2026 softs were raced far more at low-wear tracks (Abu Dhabi 1% → 61% of laps,
Las Vegas 0% → 57%). Part of that shift is a labelling change: at Baku, Montréal and Monaco, Pirelli's
"soft" moved from C6 to C5. At Abu Dhabi, Las Vegas, Singapore and Budapest it did not, so there the
shift was a genuine strategy change.

### 3. What did change: pace and strategy

- At the 17 tracks raced in both years, the median 2026 racing lap was about **2.0 s (2.2%) slower**.
- The fuel effect was stable across the rule change: 0.051–0.060 s per lap of fuel in every season
  (2025 vs 2026, Mann-Whitney p = 0.31).
- **Safety Cars shape strategy:** 75% of dry races had an SC or VSC. SCs last 4.6 laps on average and
  VSCs 1.9; 22% of SCs start on lap 1. Per-race SC probability ranges from 23% (Yas Marina) to 64%
  (Zandvoort).
- Green-flag pit loss ranges from 18.6 s to 29.2 s by circuit.

### 4. Strategy calls in 2026: losses come from individual decisions, not teams

The grader scores 14,932 lap-by-lap decisions across 20 dry 2026 races. Monaco is not graded, because strategy there is decided by track position.

![How the grader scores one decision: expected rest-of-race time for staying out versus pitting onto each tyre, regret as the gap to the best option, summed over every lap](reports/figures/grader.svg)

- **It found the season's most debated call without being told about it.** At Melbourne, Ferrari kept
  both cars out under the second Virtual Safety Car while rivals pitted. The grader estimates the call
  cost about **10 s per car**, almost all of it from staying out, not from the stop itself. Ferrari's
  stated reasons, tyre management and track position, are outside the model.
- **No team was detectably better or worse.** Median strategy cost per race ranged from 0.5 s to 4.0 s,
  but the difference between teams is not significant (Kruskal-Wallis p = 0.73), and strategy cost is
  unrelated to finishing position (Spearman ρ = 0.00, p = 0.995).
- **Herd decisions mark the model's limits.** At Monza, 17 cars stayed out during the same neutralisation,
  each at a modelled cost of about 10 s. When the whole field disagrees with the model, the likeliest
  explanation is the track position lost by stopping alone, which the model does not include.
- **Forced stops are separated from strategy.** Stops that cost 8 s or more on their own are flagged
  as possibly forced and excluded from grades. Spot checks matched reported damage (Piastri at
  Silverstone, lap 2; Lawson at Monza, lap 12).

### 5. Simulation: what a good plan looks like

For Barcelona 2025, a two-stop plan beats the best one-stop by 7.4 s in a clean race. Across 2,000
simulated races with random Safety Cars:

- Soft-heavy plans beat medium-heavy plans by about 3.7 s in the median.
- The ranking is unchanged whether an SC stop costs 45%, 60% or 75% of a green stop.
- Pitting early when a Safety Car appears near a planned stop helps in about 1 in 5 races, saving about
  3 s when it does. A naive "always react" rule backfires in about a quarter of the races where it
  is triggered, because the final stint ends up longer.

---

## The app

[f1-2026-strategy.streamlit.app](https://f1-2026-strategy.streamlit.app) is written for a non-technical
audience. Every page opens with a plain-English summary, and every chart has a note on how to read it.

| Page | What it shows |
|---|---|
| The 2026 shift | What changed in the rulebook, what changed on track, and the two headline tests |
| Race explorer | Podium, tyre strategy for every driver, lap times, Safety Car periods for any race |
| Tyre lab | The fitted tyre model for each race and whether the raw fit obeyed tyre physics |
| Strategy simulator | Pick a race, set the assumptions, get a recommended plan with reasons |
| Strategy report card | Every 2026 call graded A to F, with lap-by-lap race replays |
| How it works | Data, methods, validation and limitations |

The app reads only small derived files in `app/data/`. The warehouse is never deployed.

---

## Data

- **Source:** [FastF1](https://github.com/theOehrly/Fast-F1), official F1 timing data (an F1TV Access
  subscription is required since late 2026).
- **Scope:** every Grand Prix from 2022 to 2026: 115 races, 127,896 laps.
- **After cleaning:** 100 dry races and 90,626 green-flag racing laps.
- **Reference tables** (`sql/seeds/`): Pirelli C-compound allocation per race (2025–2026), circuit
  lengths, and driver names.

Every cleaning rule traces back to a finding in the exploration notebook:

| Rule | Why |
|---|---|
| Exclude races with more than 5% of laps on wet or intermediate tyres (14 races) | Changing conditions distort tyre wear |
| Exclude Austria 2022 | About 23% of laps are missing tyre data |
| Dry, known compounds only | Wet and unlabelled laps cannot be modelled |
| Green flag only, and not the first lap after an SC or VSC | Neutralised laps and cold-tyre restarts are not representative |
| No lap 1, in-laps or out-laps | Standing start and pit-lane time |
| No deleted laps; FastF1 timing flagged accurate | Track-limits laps and timing errors |
| Within 107% of the driver's stint median | Traffic and mistakes |

Circuits are matched by location, not event name: in 2026 the Spanish Grand Prix moved to Madrid and
Barcelona hosted the Barcelona Grand Prix.

---

## Method

![Architecture: FastF1 data to DuckDB, SQL marts, models, strategy engine, grader and the Streamlit app](reports/figures/architecture.svg)

| Component | Approach |
|---|---|
| Lap-time and tyre model | Per-race OLS: `lap_time ~ driver + compound + compound × tyre_age + laps_remaining`. Fuel and tyre age are collinear within a stint, so the fuel effect is identified across stints. |
| Physics-constrained fit | Single-race fits break basic tyre physics in 29–48% of races in every season (for example, mediums slower than hards when fresh). The simulator uses bounded least squares instead: softer compounds are at least as fast when fresh and wear at least as fast, and fuel lies in 0.02–0.12 s/lap. On physical data it matches the free fit exactly. |
| Transfer test | LightGBM with a relative target, tested within era and on 2026, plus a per-race adaptation curve and a sample-weighting experiment. |
| Pit loss | Median green-flag loss per circuit, measured against the field. SC and VSC stops are modelled at 0.6 × green, with sensitivity checks at 0.45 and 0.75. |
| Safety Car model | Lap-1 probability plus a per-lap hazard per circuit, shrunk toward the all-circuit rate with an empirical-Bayes prior worth about two races. |
| Simulator and optimizer | Lap-by-lap race time for any legal strategy (two-compound rule, observed stint limits), with an exhaustive search over one- and two-stop plans. |
| Monte Carlo | Random SC and VSC periods; fixed plans compared with plans that pit early under a Safety Car. |
| Strategy grader | On every lap, the expected rest-of-race time of each option (stay out, or pit onto each compound), using only what was known then. Future Safety Cars follow a Markov chain fitted without the race being graded. **Regret** = chosen option minus best option. Summed over a race, regrets equal the expected time lost to strategy (the performance-difference identity), so stops made too late are charged on the laps the car stayed out. |

### Validation

- **23 unit tests**, including:
  - race times checked against hand calculations;
  - the optimizer and the grader's fast plan search checked against brute force;
  - the grader's expected times matching 20,000 simulated races;
  - summed regrets equalling the time lost in a deterministic race;
  - the constrained fit repairing deliberately impossible data.
- **Statistics:** paired same-circuit tests for tyre wear, Mann-Whitney for the fuel effect,
  Kruskal-Wallis and Spearman for team and position effects.
- **Reality checks:** grader results compared with race reports (Melbourne VSC, forced stops).

---

## Repository structure

```
├── app/                          Streamlit app
│   ├── Home.py
│   ├── pages/                    six pages
│   ├── lib.py                    shared loaders, charts, plain-language helpers
│   └── data/                     small derived files the app reads (committed)
├── notebooks/
│   ├── 01_data_exploration.ipynb      profiling and cleaning decisions
│   ├── 02_fuel_and_degradation.ipynb  fuel effect, tyre wear, composition effect
│   ├── 03_transfer_test.ipynb         LightGBM transfer and adaptation
│   ├── 04_pit_loss.ipynb
│   ├── 05_safety_car.ipynb
│   ├── 06_strategy_simulator.ipynb    optimizer and Monte Carlo
│   └── 07_strategy_grader.ipynb       2026 grades and validation
├── sql/
│   ├── raw_schema.sql
│   ├── marts/                    mart_clean_laps, mart_pit_stops, mart_race_status
│   └── seeds/                    Pirelli compounds, circuit lengths, driver names
├── src/
│   ├── ingest.py                 FastF1 to DuckDB (idempotent, resumable)
│   ├── build_marts.py            loads seeds, builds SQL views
│   ├── export_app_data.py        writes app/data/
│   ├── models/degradation.py     per-race tyre models, free and physics-constrained
│   └── simulator/                race, optimize, monte_carlo, params, grader
└── tests/                        23 tests
```

## Run it yourself

```bash
python -m venv .venv
.venv\Scripts\activate                      # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python -m fastf1 auth f1tv --authenticate   # F1TV Access account required
python -m src.ingest                        # about 2 hours the first time (FastF1 allows 500 requests per hour)
python -m src.build_marts
python -m pytest -q tests

python -m src.export_app_data               # about a minute
streamlit run app/Home.py
```

The notebooks run in order, after `build_marts`.

---

## Limitations

- **One car in clean air.** The simulator and grader do not model traffic, overtaking, undercuts, team
  orders or track position, so calls made for position can look worse than they were.
- **Tyre models are fitted on the race itself.** They stand in for what teams learn in practice. Models
  fitted before the race cannot be used, because, as the transfer test shows, they do not carry over to 2026.
- **Linear tyre wear**, with no performance cliff, and stint lengths capped at the longest stints observed.
- **Small samples.** Same-circuit comparisons use 5–17 circuits per compound, and each team has about 15
  graded races, so modest real differences could go undetected. New circuits, such as Madrid, have a
  single race to learn from.
- **Assumptions:** every new set is treated as new, the starting compound is not graded, and the fuel
  coefficient also absorbs track evolution during the race.

## Prior work

Open-source projects such as [Pitwall](https://github.com/Ad1th/pitwall) and
[F1 StratLab](https://github.com/VforVitorio/F1-StratLab) build lap-time models and strategy simulators on
FastF1 data. This project asks a different question: how well those kinds of models transfer across a
major regulation change, and how to grade strategy decisions without hindsight.

## Credits

Unofficial project, not associated with Formula 1. Timing data via FastF1. Formula 1 timing data
© Formula One World Championship Ltd. Rule-change details are summarised from formula1.com.

---

**Sricharan Chaganty** · [LinkedIn](https://linkedin.com/in/sricharan-chaganty) · [GitHub](https://github.com/chaganty18)
