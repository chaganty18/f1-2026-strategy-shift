from itertools import product

import numpy as np
import pandas as pd
import pytest

from src.simulator.grader import (RaceContext, evaluate, expected_plan_cost, grade_driver,
                                  green_probs, letter)
from src.simulator.monte_carlo import SafetyCarModel, sample_lap_states
from src.simulator.race import GREEN, SC, Strategy, TyreModel, race_time

TYRE = TyreModel(base_lap_s=90.0, fuel_s_per_lap=0.05,
                 offset_s={"SOFT": -0.6, "MEDIUM": -0.3, "HARD": 0.0},
                 deg_s_per_lap={"SOFT": 0.10, "MEDIUM": 0.06, "HARD": 0.03})
NO_SC = SafetyCarModel(0, 0, 0, 0)
SOME_SC = SafetyCarModel(0, 0, 0.02, 0.02, 4.0, 2.0)


def laps_from(strategy: Strategy) -> pd.DataFrame:
    rows, lap = [], 1
    for i, (c, n) in enumerate(strategy.stints):
        for age in range(1, n + 1):
            rows.append({"lap_number": lap, "stint": i + 1, "compound": c, "tyre_life": age})
            lap += 1
    return pd.DataFrame(rows)


def test_green_probs_match_the_monte_carlo_sampler():
    states = sample_lap_states(40, SOME_SC, n_sims=40000, seed=5)    # lap 1 always green here
    g = green_probs(40, 1, GREEN, SOME_SC)
    assert np.abs((states == GREEN).mean(axis=0) - g[1:]).max() < 0.01


def test_expected_cost_matches_monte_carlo():
    """Analytic expected-cost difference of two plans = simulated mean race-time difference."""
    a, b = Strategy((("MEDIUM", 20), ("HARD", 20))), Strategy((("SOFT", 12), ("MEDIUM", 14), ("HARD", 14)))
    states = sample_lap_states(40, SOME_SC, n_sims=20000, seed=6)
    mc = np.mean([race_time(a, TYRE, 40, 22, s) - race_time(b, TYRE, 40, 22, s) for s in states])
    ctx = RaceContext(TYRE, SOME_SC, 22, np.full(40, GREEN))
    ea = expected_plan_cost(ctx, 1, "MEDIUM", 1, 40, [(20, "HARD")])
    eb = expected_plan_cost(ctx, 1, "SOFT", 1, 40, [(12, "MEDIUM"), (26, "HARD")])
    assert ea - eb == pytest.approx(mc, abs=0.1)


def test_fast_search_matches_brute_force():
    """Vectorised plan search agrees with a slow enumeration, under a Safety Car."""
    N, L = 18, 5
    state = np.full(N, GREEN); state[L - 1] = SC
    ctx = RaceContext(TYRE, SOME_SC, 20, state, max_stint={"SOFT": 9}, min_stint=3)
    ev = evaluate(ctx, L, "MEDIUM", 5, frozenset({"MEDIUM"}), N)

    comps, plans = TYRE.compounds, []
    for p1 in range(L, N + 1):
        for y in comps:
            cand = [[(p1, y)]] + [[(p1, y), (p2, z)] for p2 in range(p1 + 1, N + 1) for z in comps]
            for pl in cand:
                edges = [p for p, _ in pl] + [N]
                lens = [edges[i + 1] - edges[i] for i in range(len(pl))]
                if any(n < 3 or n > {"SOFT": 9}.get(c, N) for n, (_, c) in zip(lens, pl)):
                    continue
                if len({"MEDIUM"} | {c for _, c in pl}) < 2:
                    continue
                plans.append((expected_plan_cost(ctx, L, "MEDIUM", 5, N, pl), pl))
    best = min(c for c, _ in plans)
    stay = min(c for c, pl in plans if pl[0][0] > L)
    pit_h = min(c for c, pl in plans if pl[0] == (L, "HARD"))
    assert ev["best"] == pytest.approx(best)
    assert ev["stay"] == pytest.approx(stay)
    assert ev["pit"]["HARD"] == pytest.approx(pit_h)


def test_regrets_add_up_to_time_lost():
    """Green race, no randomness: summed regrets = race time lost vs the best plan."""
    N = 40
    ctx = RaceContext(TYRE, NO_SC, 22, np.full(N, GREEN), min_stint=3)
    late = Strategy((("MEDIUM", 32), ("HARD", 8)))
    decisions = grade_driver(ctx, laps_from(late), N)
    best = evaluate(ctx, 1, "MEDIUM", 1, frozenset({"MEDIUM"}), N)["best"]
    lost = expected_plan_cost(ctx, 1, "MEDIUM", 1, N, [(32, "HARD")]) - best
    assert lost > 1
    assert decisions.regret_s.sum() == pytest.approx(lost, abs=1e-6)
    # the regret sits on the laps it stayed out too long, not on the stop itself
    assert decisions.loc[decisions.action == "pit", "regret_s"].iloc[0] < decisions.regret_s.sum()


def test_optimal_driver_has_no_regret():
    N = 40
    ctx = RaceContext(TYRE, NO_SC, 22, np.full(N, GREEN), min_stint=3)
    ev = evaluate(ctx, 1, "MEDIUM", 1, frozenset({"MEDIUM"}), N)
    p = int(ev["best_plan"].split("lap ")[1].split(" ")[0])
    plan = Strategy((("MEDIUM", p), ("HARD", N - p))) if "," not in ev["best_plan"] else None
    if plan is not None:
        assert grade_driver(ctx, laps_from(plan), N).regret_s.abs().max() < 1e-9


def test_staying_out_under_safety_car_is_penalised():
    N = 50
    state = np.full(N, GREEN); state[21:24] = SC                     # SC on laps 22-24
    ctx = RaceContext(TYRE, SOME_SC, 22, state, min_stint=3)
    stayed = grade_driver(ctx, laps_from(Strategy((("MEDIUM", 28), ("HARD", 22)))), N)
    pitted = grade_driver(ctx, laps_from(Strategy((("MEDIUM", 22), ("HARD", 28)))), N)
    on_sc = stayed[stayed.lap.between(22, 24)]
    assert (on_sc.pit_now_gain_s > 0).all()                           # pitting under the SC was better
    assert on_sc.regret_s.sum() > 3
    assert pitted.loc[pitted.lap == 22, "regret_s"].iloc[0] < 0.5


def test_two_compound_rule_forces_a_stop():
    N = 30
    ctx = RaceContext(TYRE, NO_SC, 22, np.full(N, GREEN), min_stint=3)
    ev = evaluate(ctx, 1, "HARD", 1, frozenset({"HARD"}), N)
    assert "no more stops" not in ev["best_plan"]


def test_letter_grades():
    assert [letter(x) for x in (0.1, 1.0, 2.0, 4.0, 9.0, np.nan)] == ["A", "B", "C", "D", "F", "-"]
