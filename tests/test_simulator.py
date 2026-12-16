import numpy as np
import pandas as pd
import pytest

from src.models.degradation import fit_race_model
from src.simulator.optimize import enumerate_strategies, rank_strategies
from src.simulator.race import GREEN, SC, Strategy, TyreModel, lap_times, race_time

TYRE = TyreModel(base_lap_s=90.0, fuel_s_per_lap=0.05,
                 offset_s={"SOFT": -0.6, "MEDIUM": -0.3, "HARD": 0.0},
                 deg_s_per_lap={"SOFT": 0.10, "MEDIUM": 0.06, "HARD": 0.03})


def test_race_time_matches_hand_calculation():
    s = Strategy((("MEDIUM", 2), ("HARD", 2)))
    # lap1 M age1 rem3, lap2 M age2 rem2 (+pit 20), lap3 H age1 rem1, lap4 H age2 rem0
    expected = ((90 - 0.3 + 0.06 * 1 + 0.05 * 3) + (90 - 0.3 + 0.06 * 2 + 0.05 * 2) + 20
                + (90 + 0.03 * 1 + 0.05 * 1) + (90 + 0.03 * 2))
    assert race_time(s, TYRE, 4, pit_loss_s=20) == pytest.approx(expected)


def test_illegal_strategies_rejected():
    with pytest.raises(ValueError):
        race_time(Strategy((("HARD", 2), ("HARD", 2))), TYRE, 4, 20)   # one compound only
    with pytest.raises(ValueError):
        race_time(Strategy((("MEDIUM", 2), ("HARD", 1))), TYRE, 4, 20)  # wrong distance


def test_stop_under_safety_car_is_cheaper():
    s = Strategy((("MEDIUM", 10), ("HARD", 10)))
    green = lap_times(s, TYRE, 20, 20)
    state = np.full(20, GREEN); state[9] = SC          # SC on the in-lap (lap 10)
    sc = lap_times(s, TYRE, 20, 20, lap_state=state)
    assert sc[9] - (TYRE.base_lap_s + TYRE.fuel_s_per_lap * 10) * 1.6 == pytest.approx(20 * 0.6)
    assert green[9] - sc[9] < 20                         # pit cost reduced


def test_optimizer_trades_wear_against_pit_loss():
    low = rank_strategies(TYRE, 50, pit_loss_s=22)
    high_wear = TyreModel(90, 0.05, TYRE.offset_s, {"SOFT": 0.30, "MEDIUM": 0.25, "HARD": 0.20})
    high = rank_strategies(high_wear, 50, pit_loss_s=22)
    assert low.loc[0, "stops"] == 1        # gentle wear: one stop is enough
    assert high.loc[0, "stops"] == 2       # heavy wear: worth stopping twice


def test_enumeration_respects_rules():
    strats = list(enumerate_strategies(30, ("SOFT", "MEDIUM", "HARD"), max_stops=2,
                                       min_stint=5, max_stint={"SOFT": 12}))
    assert all(s.is_legal(30) for s in strats)
    assert all(n >= 5 for s in strats for _, n in s.stints)
    assert all(n <= 12 for s in strats for c, n in s.stints if c == "SOFT")


def test_fit_recovers_known_parameters():
    rng = np.random.default_rng(0)
    rows = []
    for d in range(16):
        pit = rng.integers(15, 35)
        first = ["SOFT", "MEDIUM"][d % 2]
        for lap in range(2, 51):
            comp, age = (first, lap - 1) if lap <= pit else ("HARD", lap - pit)
            t = (TYRE.base_lap_s + 0.1 * d + TYRE.offset_s[comp] + TYRE.deg_s_per_lap[comp] * age
                 + TYRE.fuel_s_per_lap * (50 - lap) + rng.normal(0, 0.15))
            rows.append((f"D{d:02d}", comp, age, 50 - lap, t))
    laps = pd.DataFrame(rows, columns=["driver", "compound", "tyre_life", "laps_remaining", "lap_time_s"])
    m = fit_race_model(laps)
    assert m.fuel_s_per_lap == pytest.approx(0.05, abs=0.01)
    for c in ("SOFT", "MEDIUM", "HARD"):
        assert m.deg_s_per_lap[c] == pytest.approx(TYRE.deg_s_per_lap[c], abs=0.01)
    assert m.offset_s["SOFT"] == pytest.approx(-0.6, abs=0.15)


def _synthetic_race(rare_hard=False, seed=1):
    rng = np.random.default_rng(seed)
    rows = []
    for d in range(16):
        pit = rng.integers(15, 35)
        first = ["SOFT", "MEDIUM"][d % 2]
        second = "HARD" if (not rare_hard or d < 2) else ("MEDIUM" if first == "SOFT" else "SOFT")
        for lap in range(2, 51):
            if rare_hard and d < 2 and lap > pit + 10:
                continue                                   # only a few hard laps in the whole race
            comp, age = (first, lap - 1) if lap <= pit else (second, lap - pit)
            t = (TYRE.base_lap_s + TYRE.offset_s[comp] + TYRE.deg_s_per_lap[comp] * age
                 + TYRE.fuel_s_per_lap * (50 - lap) + rng.normal(0, 0.15))
            rows.append((f"D{d:02d}", comp, age, 50 - lap, t))
    return pd.DataFrame(rows, columns=["driver", "compound", "tyre_life", "laps_remaining", "lap_time_s"])


def test_rare_compound_is_dropped_and_physics_check_passes():
    from src.models.degradation import check_tyre_model
    m = fit_race_model(_synthetic_race(rare_hard=True))
    assert np.isnan(m.deg_s_per_lap["HARD"])               # too few hard laps: left out
    assert m.compounds == ("SOFT", "MEDIUM")
    assert m.offset_s["SOFT"] - m.offset_s["MEDIUM"] == pytest.approx(-0.3, abs=0.15)
    assert check_tyre_model(m) == []


def test_physics_check_flags_impossible_model():
    from src.models.degradation import check_tyre_model
    bad = TyreModel(76.6, 0.058, {"SOFT": 1.49, "MEDIUM": 2.01, "HARD": 0.0},
                    {"SOFT": 0.096, "MEDIUM": 0.065, "HARD": 0.322})   # the Barcelona 2025 fit
    assert len(check_tyre_model(bad)) >= 2
