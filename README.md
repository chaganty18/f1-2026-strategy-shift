# Did the Rulebook Break the Model?
### F1 race strategy analytics across the 2026 regulation change

**Status:** work in progress. Data pipeline, cleaning and first analysis are done; modeling and strategy simulator in progress.

In 2026 Formula 1 introduced new cars, new power units and narrower tyres. This project asks
what that change did to race strategy, using every race lap from 2022 to 2026:

- How did tyre degradation change under the new rules?
- Do lap-time and degradation models trained on 2022–2025 still work in 2026, and how fast do they recover?
- Given those models, which pit-stop strategies were actually optimal, and how much time did teams lose to their strategy calls?

---

## Key findings so far

![Pooled vs same-circuit degradation](reports/figures/degradation_pooled_vs_same_circuit.png)

**1. 2026 tyres did not get more durable. The pooled data only made it look that way.**
Pooled across all races, fuel-corrected soft-tyre degradation appeared to fall by about half
in 2026 (0.062 → 0.030 s per lap of tyre age). But compound choice depends on the circuit,
and in 2026 softs were raced far more at low-wear tracks. Comparing each circuit against
itself, 2025 vs 2026, there is no significant change for any compound:

| Compound | Circuits | 2025 wear (s/lap) | 2026 wear (s/lap) | p (Wilcoxon) |
|---|---|---|---|---|
| Soft   | 5  | 0.055 | 0.057 | 0.63 |
| Medium | 17 | 0.046 | 0.055 | 0.31 |
| Hard   | 9  | 0.036 | 0.044 | 0.16 |

The result holds with a looser lap threshold (soft 6, hard 10 circuits; all p > 0.27).

**2. What did change is strategy and pace.**
At the same venues, teams switched heavily to the soft tyre in 2026 (Abu Dhabi: 1% → 61% of
laps, Las Vegas: 0% → 57%), and cars were roughly 3 s per lap slower.

**3. The fuel effect is stable across the regulation change.**
Estimated from lap times alone with a per-race regression, the fuel effect is
0.051–0.060 s per lap of fuel in every season, in line with the physics-based estimate
(~0.05–0.06), and 2025 vs 2026 is not significantly different (Mann-Whitney U, p = 0.31).

---

## Data

- **Source:** [FastF1](https://github.com/theOehrly/Fast-F1), official F1 timing data
  (requires an F1TV Access subscription since late 2026).
- **Scope:** all Grand Prix races, 2022–2026 (the ground-effect era plus the new rules): **115 races, ~128,000 laps**.
- **After cleaning:** **100 dry races, 90,626 green-flag racing laps.**

Every cleaning rule traces back to a finding in the exploration notebook:

| Rule | Why |
|---|---|
| Exclude races with >5% laps on wet/intermediate tyres (14 races) | Changing track conditions distort tyre wear |
| Exclude Austria 2022 | ~23% of laps missing tyre data |
| Dry compounds only, known compound | Wet laps and unlabeled laps can't be modeled |
| Green flag only (`track_status = '1'`), and not the first lap after an SC/VSC | Safety Car laps and cold-tyre restarts aren't representative |
| No lap 1, in-laps or out-laps | Standing start and pit-lane time |
| No deleted laps; FastF1 timing flagged accurate | Track-limits laps and timing errors |
| Within 107% of the driver's stint median | Traffic and mistakes |

Circuits are matched by location, not event name: in 2026 the Spanish GP moved to Madrid,
Barcelona became the "Barcelona GP", and the Bahrain GP was held at Sepang, Malaysia.

---

## Method

1. **Ingestion:** FastF1 → DuckDB raw layer. Idempotent, resumable, handles API rate limits.
2. **Cleaning mart:** `mart_clean_laps`, a single SQL view (CTEs and window functions:
   `LAG`, windowed `MEDIAN`) that every model and chart reads from.
3. **Fuel correction:** per-race OLS regression,
   `lap_time ~ driver + compound + compound × tyre_age + laps_remaining`.
   Fuel and tyre age are perfectly collinear within a stint, so the fuel effect is
   identified across stints, as drivers pit on different laps.
4. **Degradation:** fuel-corrected time lost versus the start of each stint, by tyre age;
   then a paired same-circuit comparison to remove track-mix confounding.

### Coming next
- Lap-time model (LightGBM) trained on 2022–25 and tested on 2026: how much worse is it, and how fast does it recover race by race?
- Pit-loss and Safety Car models
- Monte Carlo strategy simulator and a decision-time strategy grader for 2026
- Interactive Streamlit app

---

## Repository structure

```
├── sql/
│   ├── raw_schema.sql            # raw tables
│   └── marts/
│       └── mart_clean_laps.sql   # documented cleaning rules
├── src/
│   ├── config.py
│   ├── ingest.py                 # FastF1 → DuckDB
│   └── build_marts.py            # builds SQL views
├── notebooks/
│   ├── 01_data_exploration.ipynb # data profiling → cleaning decisions
│   └── 02_fuel_and_degradation.ipynb
└── reports/figures/
```

## Run it yourself

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt

python -m fastf1 auth f1tv --authenticate   # F1TV Access account required
python -m src.ingest                        # ~2 hours first run (FastF1 allows 500 requests/hour)
python -m src.build_marts
```
Then open the notebooks in order.

---

## Limitations

- Same-circuit comparisons rely on small samples (5–17 circuits per compound), so modest real changes could go undetected.
- Tyre labels (Soft/Medium/Hard) are not yet mapped to Pirelli C-compounds, which differ by race and year.
- The fuel coefficient also absorbs track evolution over the race.
- No traffic or overtaking model (yet).

## Prior work

Open-source projects such as [Pitwall](https://github.com/Ad1th/pitwall) and
[F1 StratLab](https://github.com/VforVitorio/F1-StratLab) build lap-time models and strategy
simulators on FastF1 data. This project focuses on a different question: how well
those kinds of models transfer across a major regulation change.

---

**Sricharan Chaganty** · [LinkedIn](https://linkedin.com/in/sricharan-chaganty) · [GitHub](https://github.com/chaganty18)
