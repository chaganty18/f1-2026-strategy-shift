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


def test_physical_fit_matches_free_fit_when_data_is_physical():
    from src.models.degradation import fit_race_model_physical
    laps = _synthetic_race()
    free, phys = fit_race_model(laps), fit_race_model_physical(laps)
    for c in ("SOFT", "MEDIUM", "HARD"):
        assert phys.deg_s_per_lap[c] == pytest.approx(free.deg_s_per_lap[c], abs=1e-6)
        assert (phys.offset_s[c] - phys.offset_s["HARD"]) == pytest.approx(
            free.offset_s[c] - free.offset_s["HARD"], abs=1e-6)
    assert phys.fuel_s_per_lap == pytest.approx(free.fuel_s_per_lap, abs=1e-6)


def test_physical_fit_repairs_an_impossible_race():
    """Data where mediums look slower AND longer-lasting than hards: the free fit breaks physics."""
    from src.models.degradation import check_tyre_model, fit_race_model_physical
    rng = np.random.default_rng(3)
    truth_off = {"SOFT": -0.6, "MEDIUM": 0.4, "HARD": 0.0}           # medium slower than hard...
    truth_deg = {"SOFT": 0.10, "MEDIUM": 0.02, "HARD": 0.05}          # ...and wearing slower
    rows = []
    for d in range(16):
        pit = rng.integers(15, 35)
        first, second = ["SOFT", "MEDIUM"][d % 2], "HARD"
        for lap in range(2, 51):
            comp, age = (first, lap - 1) if lap <= pit else (second, lap - pit)
            t = 90 + truth_off[comp] + truth_deg[comp] * age + 0.05 * (50 - lap) + rng.normal(0, 0.15)
            rows.append((f"D{d:02d}", comp, age, 50 - lap, t))
    laps = pd.DataFrame(rows, columns=["driver", "compound", "tyre_life", "laps_remaining", "lap_time_s"])
    assert check_tyre_model(fit_race_model(laps)) != []
    phys = fit_race_model_physical(laps)
    assert check_tyre_model(phys) == []
    assert phys.offset_s["MEDIUM"] <= phys.offset_s["HARD"] + 1e-9
    assert phys.deg_s_per_lap["MEDIUM"] >= phys.deg_s_per_lap["HARD"] - 1e-9


def test_physics_check_flags_impossible_model():
    from src.models.degradation import check_tyre_model
    bad = TyreModel(76.6, 0.058, {"SOFT": 1.49, "MEDIUM": 2.01, "HARD": 0.0},
                    {"SOFT": 0.096, "MEDIUM": 0.065, "HARD": 0.322})   # the Barcelona 2025 fit
    assert len(check_tyre_model(bad)) >= 2


# ---------- Monte Carlo ----------
from src.simulator.monte_carlo import (SafetyCarModel, make_flexible, sample_lap_states,
                                       simulate, summarise)
from src.simulator.race import VSC


def test_no_safety_cars_when_rates_are_zero():
    states = sample_lap_states(50, SafetyCarModel(0, 0, 0, 0), n_sims=200)
    assert (states == GREEN).all()


def test_safety_car_frequency_and_length():
    scm = SafetyCarModel(p_lap1_sc=0.2, p_lap1_vsc=0.0, sc_rate=0.0, vsc_rate=0.0, sc_mean_laps=4.0)
    states = sample_lap_states(30, scm, n_sims=20000, seed=1)
    assert (states[:, 0] == SC).mean() == pytest.approx(0.2, abs=0.02)
    with_sc = states[states[:, 0] == SC]
    assert (with_sc == SC).sum(axis=1).mean() == pytest.approx(4.0, abs=0.3)


def test_flexible_moves_stop_to_safety_car():
    s = Strategy((("MEDIUM", 25), ("HARD", 25)))
    state = np.full(50, GREEN); state[19:22] = SC            # SC on laps 20-22, planned stop lap 25
    assert make_flexible(s, state, window=8).pit_laps == [20]
    state2 = np.full(50, GREEN); state2[9] = SC              # SC on lap 10: outside the window
    assert make_flexible(s, state2, window=8).pit_laps == [25]


def test_flexible_beats_fixed_when_safety_cars_are_common():
    scm = SafetyCarModel(0.1, 0.0, 0.03, 0.02)
    states = sample_lap_states(50, scm, n_sims=300, seed=2)
    s = [Strategy((("MEDIUM", 25), ("HARD", 25)))]
    fixed = simulate(s, TYRE, 50, 22, states, flexible=False)
    flex = simulate(s, TYRE, 50, 22, states, flexible=True)
    assert flex.race_time_s.mean() < fixed.race_time_s.mean()          # better on average
    changed = flex.race_time_s.values != fixed.race_time_s.values
    # not better in *every* race: stopping early can leave a longer, more worn final stint
    assert (flex.race_time_s.values[changed] < fixed.race_time_s.values[changed]).mean() > 0.5


def test_summary_win_shares_sum_to_one():
    states = sample_lap_states(50, SafetyCarModel(0.1, 0.0, 0.02, 0.02), n_sims=100, seed=3)
    s = [Strategy((("MEDIUM", 25), ("HARD", 25))), Strategy((("SOFT", 15), ("MEDIUM", 20), ("HARD", 15)))]
    summ = summarise(simulate(s, TYRE, 50, 22, states))
    assert summ["win_share"].sum() == pytest.approx(1.0)
