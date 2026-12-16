import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import lib                                   # noqa: E402
import streamlit as st                       # noqa: E402

lib.page_setup("Model card")
st.title("🔍 How it works")
lib.plain("This page is for readers who want the details: where the data comes from, how each model works, how I checked it, and what it can't do.", label="FOR THE CURIOUS")
st.markdown("""
### Data
- **Source:** FastF1 timing data for every race, 2022–2026 (115 races). Wet races (more than 5% of laps on
  intermediates or wets) are excluded, leaving **100 dry races**.
- **Clean laps:** green-flag laps only, no in- or out-laps, no lap 1, not deleted, and within 107% of the stint median
  (90,626 laps).
- **Compounds:** Pirelli's C-numbers per race (a seed table), because "soft" means different rubber at
  different tracks and in different years.

### Models
| Component | Method |
|---|---|
| Lap time | Per-race OLS: driver + compound + compound × tyre age + laps remaining (fuel) |
| Physics-constrained fit | Same model, bounded least squares: softer = faster fresh and wears at least as fast; fuel 0.02–0.12 s/lap |
| Transfer test | LightGBM trained on 2022–25, tested on held-out old-era races and on 2026 |
| Pit loss | Median green-flag loss per circuit vs the field; SC/VSC stops = 0.6 × green (sensitivity 0.45–0.75) |
| Safety Cars | Lap-1 probability + per-lap hazard per circuit, shrunk toward the all-circuit rate (prior ≈ 2 races) |
| Simulator | Lap-by-lap race time for any legal strategy; exhaustive 1- and 2-stop search |
| Monte Carlo | Random SC/VSC periods; fixed plans vs plans that pit early under a Safety Car |
| Grader | Per-lap expected rest-of-race time for each option (Markov Safety Car model); regret = chosen − best |

### Validation
- **Unit tests (23):** hand-calculated race times; the optimizer vs brute force; the grader's expected times
  match 20,000 simulated races; summed regrets equal the time lost in deterministic races; the constrained fit
  equals the free fit on physical data and repairs impossible data.
- **Statistics:** same-circuit paired tests for degradation; Mann-Whitney for fuel; Kruskal-Wallis for team
  differences.
- **Reality checks:** the grader, with no hindsight about Safety Car timing, put Ferrari's decision to stay out
  under the Melbourne 2026 VSCs among the season's costliest calls. Flagged "forced" stops matched reported
  damage (Piastri, Silverstone; Lawson, Monza).

### Limitations
- **One car in clean air:** no traffic, undercuts, overcuts, team orders or track position. Calls made for
  position can look worse than they were.
- **Linear tyre wear**, with no performance cliff; stint lengths are capped at the longest stints seen.
- **Tyre models are fitted on the race itself**, standing in for what teams learn in practice. Pre-race models
  can't be used, because, as the transfer test shows, they don't carry over to 2026.
- **Single-race fits break physics in 29–48% of races** in every season, hence the constrained fit.
- **Every new set is assumed to be new**, and the starting compound choice is not graded.

### Credits
Unofficial and not associated with Formula 1. Data via [FastF1](https://github.com/theOehrly/Fast-F1);
Formula 1 timing data © Formula One World Championship Ltd. Built by Sricharan Chaganty.
""")
