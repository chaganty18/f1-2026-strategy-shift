"""
Monte Carlo strategy evaluation with random Safety Cars and VSCs.

For each simulated race, SC/VSC periods are drawn from a SafetyCarModel
(notebooks/05_safety_car.ipynb). Each strategy is then run two ways:
  fixed    : stop on the planned laps no matter what
  flexible : if an SC/VSC is out within `window` laps before a planned stop,
             pit on the first neutralised lap instead (what teams do)
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.simulator.race import GREEN, SC, VSC, Strategy, TyreModel, race_time


@dataclass(frozen=True)
class SafetyCarModel:
    p_lap1_sc: float          # chance of an SC starting on lap 1
    p_lap1_vsc: float
    sc_rate: float            # chance per lap (lap 2+) of a new SC starting
    vsc_rate: float
    sc_mean_laps: float = 4.6
    vsc_mean_laps: float = 1.9


def sample_lap_states(race_laps: int, scm: SafetyCarModel, n_sims: int, seed: int = 0) -> np.ndarray:
    """Array (n_sims, race_laps) of GREEN / SC / VSC for each simulated race."""
    rng = np.random.default_rng(seed)
    states = np.full((n_sims, race_laps), GREEN, dtype=int)
    current = np.full(n_sims, GREEN, dtype=int)
    remaining = np.zeros(n_sims, dtype=int)        # laps left in the current SC/VSC period

    for lap in range(race_laps):
        active = remaining > 0
        states[active, lap] = current[active]
        remaining[active] -= 1

        free = ~active
        p_sc = scm.p_lap1_sc if lap == 0 else scm.sc_rate
        p_vsc = scm.p_lap1_vsc if lap == 0 else scm.vsc_rate
        u = rng.random(n_sims)
        start_sc = free & (u < p_sc)
        start_vsc = free & ~start_sc & (u < p_sc + p_vsc)

        for start, kind, mean in ((start_sc, SC, scm.sc_mean_laps), (start_vsc, VSC, scm.vsc_mean_laps)):
            length = rng.geometric(1.0 / mean, n_sims)          # period length, average = mean
            states[start, lap] = kind
            current[start] = kind
            remaining[start] = length[start] - 1
    return states


def make_flexible(strategy: Strategy, lap_state: np.ndarray, window: int = 8, min_stint: int = 5) -> Strategy:
    """Move each planned stop to the first SC/VSC lap within `window` laps before it (if any)."""
    compounds = [c for c, _ in strategy.stints]
    race_laps = strategy.total_laps
    new_pits, prev = [], 0
    for p in strategy.pit_laps:
        earliest = max(prev + min_stint, p - window)
        neutral = [lap for lap in range(earliest, p + 1) if lap_state[lap - 1] != GREEN]
        new_pits.append(neutral[0] if neutral else p)
        prev = new_pits[-1]
    edges = [0] + new_pits + [race_laps]
    return Strategy(tuple((c, edges[i + 1] - edges[i]) for i, c in enumerate(compounds)))


def simulate(strategies: list, tyre: TyreModel, race_laps: int, pit_loss_s: float,
             lap_states: np.ndarray, flexible: bool = True, window: int = 8,
             start_age: int = 1) -> pd.DataFrame:
    """Race time for every (strategy, simulated race). Long format: strategy, sim, race_time_s."""
    rows = []
    for s in strategies:
        for i, state in enumerate(lap_states):
            plan = make_flexible(s, state, window) if flexible else s
            rows.append((s.label, i, race_time(plan, tyre, race_laps, pit_loss_s, state, start_age)))
    return pd.DataFrame(rows, columns=["strategy", "sim", "race_time_s"])


def summarise(results: pd.DataFrame) -> pd.DataFrame:
    """Per strategy: median and spread of race time, and how often it is the fastest plan."""
    best = results.loc[results.groupby("sim")["race_time_s"].idxmin(), "strategy"]
    win_share = best.value_counts(normalize=True)
    s = (results.groupby("strategy")["race_time_s"]
                .agg(median_s="median",
                     p10_s=lambda x: x.quantile(0.10),
                     p90_s=lambda x: x.quantile(0.90)))
    s["win_share"] = win_share.reindex(s.index).fillna(0.0)
    s["median_gap_s"] = s["median_s"] - s["median_s"].min()
    return s.sort_values("median_s")


def candidates(ranked: pd.DataFrame, n: int = 12) -> list:
    """Best strategy of each distinct plan (compound sequence), from optimize.rank_strategies."""
    plan = ranked["strategy"].str.replace(r"\d+", "", regex=True)       # 'M24-S21-S21' -> 'M-S-S'
    return list(ranked.assign(plan=plan).drop_duplicates("plan").head(n)["obj"])
