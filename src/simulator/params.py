"""
Model inputs for the simulator, read from the DuckDB marts.
Same logic as notebooks/04_pit_loss.ipynb and notebooks/05_safety_car.ipynb, in reusable form.
"""
import duckdb
import pandas as pd

from src.config import DB_PATH
from src.simulator.monte_carlo import SafetyCarModel

SC_PIT_FACTOR = 0.6       # SC/VSC stop = 60% of a green stop (notebook 04)


def _q(sql: str, params=None) -> pd.DataFrame:
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        return con.execute(sql, params or []).df()


def green_pit_loss(circuit: str) -> float:
    """Median green-flag pit loss at a circuit (seconds); all-circuit median if no data."""
    df = _q("""
        SELECT circuit, MEDIAN(pit_loss_s) AS loss FROM mart_pit_stops
        WHERE NOT under_sc AND NOT under_vsc AND NOT red_flag AND pit_loss_s BETWEEN 5 AND 60
        GROUP BY circuit
    """).set_index("circuit")["loss"]
    return float(df.get(circuit, df.median()))


def max_stint() -> dict:
    """Longest stints seen per compound (95th percentile), to keep the optimizer within observed ranges."""
    df = _q("""
        SELECT compound, quantile_cont(stint_len, 0.95) AS max_len
        FROM (SELECT season, round, driver, stint, compound, MAX(stint_lap) AS stint_len
              FROM mart_clean_laps GROUP BY ALL)
        GROUP BY compound
    """)
    return df.set_index("compound")["max_len"].round().astype(int).to_dict()


def safety_car_model(circuit: str, prior_races: float = 2.0, exclude: tuple | None = None) -> SafetyCarModel:
    """
    Lap-1 SC/VSC chance (all circuits) and per-lap rates from lap 2 (this circuit),
    shrunk toward the overall rate with a prior worth `prior_races` races (empirical Bayes).

    exclude: (season, round) to leave out, so a race is never judged with its own Safety Cars.
    """
    status = _q("SELECT season, round, circuit, lap_number, sc, vsc, sc_start, vsc_start FROM mart_race_status")
    if exclude is not None:
        status = status[~((status.season == exclude[0]) & (status["round"] == exclude[1]))]
    lap1 = status[status.lap_number == 1]
    later = status[status.lap_number >= 2]
    if later.empty:                                   # no history at all: neutral defaults
        return SafetyCarModel(0.13, 0.01, 0.004, 0.007)

    laps_per_race = later.groupby(["season", "round"]).size().median()
    prior_laps = prior_races * laps_per_race
    g_sc = later.sc_start.sum() / len(later)
    g_vsc = later.vsc_start.sum() / len(later)

    here = later[later.circuit == circuit]
    sc_rate = (here.sc_start.sum() + g_sc * prior_laps) / (len(here) + prior_laps)
    vsc_rate = (here.vsc_start.sum() + g_vsc * prior_laps) / (len(here) + prior_laps)

    n_sc, n_vsc = status.sc_start.sum(), status.vsc_start.sum()
    return SafetyCarModel(
        p_lap1_sc=float(lap1.sc_start.mean()),
        p_lap1_vsc=float(lap1.vsc_start.mean()),
        sc_rate=float(sc_rate),
        vsc_rate=float(vsc_rate),
        sc_mean_laps=float(status.sc.sum() / n_sc) if n_sc else 4.6,
        vsc_mean_laps=float(status.vsc.sum() / n_vsc) if n_vsc else 1.9,
    )
