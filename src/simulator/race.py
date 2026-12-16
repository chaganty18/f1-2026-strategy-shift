"""
Race simulator: total race time for one strategy.

A strategy is a sequence of stints, e.g. MEDIUM for 22 laps then HARD for 31 laps.
Each green-flag lap is modelled as

    lap time = base pace + compound offset + wear rate x tyre age + fuel effect x laps remaining

which is the same per-race regression used in notebooks/02 (see src/models/degradation.py).

Limitations (v1): no traffic or overtaking, linear tyre wear, one car in isolation.
"""
from dataclasses import dataclass

import numpy as np

DRY = ("SOFT", "MEDIUM", "HARD")
SHORT = {"SOFT": "S", "MEDIUM": "M", "HARD": "H"}

GREEN, SC, VSC = 0, 1, 2          # lap states
SC_SLOWDOWN = 1.6                 # SC/VSC laps take ~60% longer than a racing lap
SC_PIT_FACTOR = 0.6               # a stop under SC/VSC costs 60% of a green-flag stop (notebook 04)


@dataclass(frozen=True)
class TyreModel:
    """Lap-time model for one car at one race."""
    base_lap_s: float              # fresh HARD, empty tank
    fuel_s_per_lap: float          # seconds per lap of fuel remaining
    offset_s: dict                 # compound -> pace vs HARD on fresh tyres (negative = faster)
    deg_s_per_lap: dict            # compound -> seconds lost per lap of tyre age

    @property
    def compounds(self) -> tuple:
        """Compounds this model can simulate (those with finite parameters)."""
        return tuple(c for c in DRY
                     if np.isfinite(self.offset_s.get(c, np.nan))
                     and np.isfinite(self.deg_s_per_lap.get(c, np.nan)))


@dataclass(frozen=True)
class Strategy:
    """Stints as ((compound, laps), ...), e.g. (("MEDIUM", 22), ("HARD", 31))."""
    stints: tuple

    @property
    def stops(self) -> int:
        return len(self.stints) - 1

    @property
    def total_laps(self) -> int:
        return sum(n for _, n in self.stints)

    @property
    def pit_laps(self) -> list:
        """Lap numbers on which the car pits (end of each stint except the last)."""
        return list(np.cumsum([n for _, n in self.stints])[:-1])

    @property
    def label(self) -> str:
        """Readable label, e.g. 'M22-H31'."""
        return "-".join(f"{SHORT[c]}{n}" for c, n in self.stints)

    def is_legal(self, race_laps: int) -> bool:
        """Covers the full distance and uses at least two dry compounds (F1 dry-race rule)."""
        return (self.total_laps == race_laps
                and all(n >= 1 for _, n in self.stints)
                and len({c for c, _ in self.stints}) >= 2)


def lap_times(strategy: Strategy, tyre: TyreModel, race_laps: int,
              pit_loss_s: float, lap_state=None, start_age: int = 1) -> np.ndarray:
    """
    Time for every lap of the race (seconds), including pit loss on stop laps.

    lap_state: array of length race_laps with GREEN / SC / VSC per lap (default: all green).
    start_age: age of the first set at the start (e.g. 4 for a soft used in qualifying).
    """
    if not strategy.is_legal(race_laps):
        raise ValueError(f"illegal strategy {strategy.label} for a {race_laps}-lap race")
    if lap_state is None:
        lap_state = np.zeros(race_laps, dtype=int)

    lap = np.arange(1, race_laps + 1)
    laps_remaining = race_laps - lap

    # tyre compound and age on every lap
    compound = np.concatenate([[c] * n for c, n in strategy.stints])
    age = np.concatenate([np.arange(n) + (start_age if i == 0 else 1)
                          for i, (_, n) in enumerate(strategy.stints)])

    offset = np.array([tyre.offset_s[c] for c in compound])
    deg = np.array([tyre.deg_s_per_lap[c] for c in compound])

    green = tyre.base_lap_s + offset + deg * age + tyre.fuel_s_per_lap * laps_remaining
    neutral = (tyre.base_lap_s + tyre.fuel_s_per_lap * laps_remaining) * SC_SLOWDOWN
    times = np.where(lap_state == GREEN, green, neutral)

    # pit loss is added to the in-lap; cheaper if that lap is under SC/VSC
    for p in strategy.pit_laps:
        factor = SC_PIT_FACTOR if lap_state[p - 1] != GREEN else 1.0
        times[p - 1] += pit_loss_s * factor
    return times


def race_time(strategy: Strategy, tyre: TyreModel, race_laps: int,
              pit_loss_s: float, lap_state=None, start_age: int = 1) -> float:
    """Total race time in seconds."""
    return float(lap_times(strategy, tyre, race_laps, pit_loss_s, lap_state, start_age).sum())
