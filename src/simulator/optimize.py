"""
Search every legal 1-stop and 2-stop strategy and rank them by simulated race time.
"""
from itertools import product

import pandas as pd

from src.simulator.race import Strategy, TyreModel, race_time


def enumerate_strategies(race_laps: int, compounds: tuple, max_stops: int = 2,
                         min_stint: int = 5, max_stint: dict | None = None):
    """
    Yield every legal strategy with 1..max_stops stops.

    min_stint: shortest stint allowed (laps).
    max_stint: optional {compound: longest stint seen in the data}, so the optimizer
               can't rely on stints far beyond anything observed (linear wear has no 'cliff').
    """
    max_stint = max_stint or {}

    def ok(c, n):
        return min_stint <= n <= max_stint.get(c, race_laps)

    for stops in range(1, max_stops + 1):
        n_stints = stops + 1
        for combo in product(compounds, repeat=n_stints):
            if len(set(combo)) < 2:          # must use two different dry compounds
                continue
            yield from _split(race_laps, combo, ok)


def _split(remaining, combo, ok, done=()):
    """All ways to split `remaining` laps across the stints in `combo`."""
    if len(combo) == 1:
        if ok(combo[0], remaining):
            yield Strategy(done + ((combo[0], remaining),))
        return
    for n in range(1, remaining):
        if ok(combo[0], n):
            yield from _split(remaining - n, combo[1:], ok, done + ((combo[0], n),))


def rank_strategies(tyre: TyreModel, race_laps: int, pit_loss_s: float,
                    max_stops: int = 2, min_stint: int = 5, max_stint: dict | None = None,
                    start_age: int = 1) -> pd.DataFrame:
    """Simulate every legal strategy (green-flag race) and rank by total time."""
    rows = []
    for s in enumerate_strategies(race_laps, tyre.compounds, max_stops, min_stint, max_stint):
        rows.append({"strategy": s.label, "stops": s.stops, "pit_laps": s.pit_laps,
                     "race_time_s": race_time(s, tyre, race_laps, pit_loss_s, start_age=start_age),
                     "obj": s})
    out = pd.DataFrame(rows).sort_values("race_time_s").reset_index(drop=True)
    out["gap_s"] = out["race_time_s"] - out["race_time_s"].iloc[0]
    return out
