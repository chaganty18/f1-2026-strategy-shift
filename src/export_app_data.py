"""
Export small, derived datasets for the Streamlit app into app/data/.

The DuckDB warehouse and data/ are never committed, so the deployed app reads only these files.
Run from the repo root after build_marts:

    python -m src.export_app_data
"""
import json
import time

import duckdb
import numpy as np
import pandas as pd

from src.config import DB_PATH, ROOT
import src.models.degradation as dm
from src.models.degradation import check_tyre_model, compound_counts, fit_race_model, fit_race_model_physical
from src.simulator.grader import driver_report, grade_season, safety_car_events, stop_report
from src.simulator.params import max_stint, safety_car_model
from src.simulator.race import DRY

OUT = ROOT / "app" / "data"
GRADE_SEASON = 2026
WEAR_MIN_LAPS = 50       # same-track wear comparison uses the notebook 02 threshold (>= 50 clean laps)


def q(sql):
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        return con.execute(sql).df()


def save(df: pd.DataFrame, name: str):
    df.to_parquet(OUT / f"{name}.parquet", index=False, compression="zstd")
    print(f"  {name:<14} {len(df):>7,} rows")


def tyre_rows(races: pd.DataFrame, clean: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Physics-constrained tyre model per race (for the simulator) + free-fit wear per compound (for the 2026 shift page)."""
    models, deg = [], []
    for r in races.itertuples():
        laps = clean[(clean.season == r.season) & (clean["round"] == r.round)]
        try:
            phys, free = fit_race_model_physical(laps), fit_race_model(laps)
        except ValueError:
            continue
        issues = check_tyre_model(free)
        row = {"season": r.season, "round": r.round, "circuit": r.circuit,
               "base_lap_s": phys.base_lap_s, "fuel_s_per_lap": phys.fuel_s_per_lap,
               "free_fuel_s_per_lap": free.fuel_s_per_lap,
               "constrained": bool(issues), "free_fit_issues": "; ".join(issues)}
        for c in DRY:
            row |= {f"offset_{c}": phys.offset_s[c], f"deg_{c}": phys.deg_s_per_lap[c],
                    f"free_offset_{c}": free.offset_s[c] - free.offset_s.get("HARD", 0.0)
                    if np.isfinite(free.offset_s.get("HARD", np.nan)) else np.nan,
                    f"free_deg_{c}": free.deg_s_per_lap[c]}
        models.append(row)
        # wear per compound for the 2026-shift page: looser threshold, like notebook 02
        old = dm.MIN_LAPS
        try:
            dm.MIN_LAPS = WEAR_MIN_LAPS
            wear, counts = fit_race_model(laps), compound_counts(laps)
        except ValueError:
            continue
        finally:
            dm.MIN_LAPS = old
        for c in DRY:
            if np.isfinite(wear.deg_s_per_lap[c]):
                deg.append({"season": r.season, "round": r.round, "circuit": r.circuit, "compound": c,
                            "deg_s_per_lap": wear.deg_s_per_lap[c], "laps": int(counts.loc[c, "laps"])})
    return pd.DataFrame(models), pd.DataFrame(deg)


def main():
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"Exporting app data to {OUT}")

    races = q("""SELECT season, round, ANY_VALUE(event_name) AS event_name, ANY_VALUE(circuit) AS circuit,
                        ANY_VALUE(race_laps) AS race_laps
                 FROM mart_clean_laps GROUP BY season, round ORDER BY season, round""")
    # track length: the latest layout in use that season (sql/seeds/circuits.csv)
    lengths = q("SELECT circuit, first_season, length_km FROM seed_circuits")
    races["length_km"] = [
        (lambda m: float(m.sort_values("first_season").length_km.iloc[-1]) if not m.empty else float("nan"))(
            lengths[(lengths.circuit == r.circuit) & (lengths.first_season <= r.season)])
        for r in races.itertuples()]
    races["distance_km"] = (races.race_laps * races.length_km).round(1)
    missing = sorted(races.loc[races.length_km.isna(), "circuit"].unique())
    if missing:
        print(f"  ! no track length for: {missing} (add them to sql/seeds/circuits.csv)")
    save(races, "races")

    drivers = q("SELECT driver, full_name FROM seed_drivers")
    unknown = sorted(set(q("SELECT DISTINCT driver FROM raw_laps").driver) - set(drivers.driver))
    if unknown:
        print(f"  ! no full name for: {unknown} (add them to sql/seeds/drivers.csv)")
    save(drivers, "drivers")

    laps = q("""
        SELECT r.season, r.round, r.driver, r.driver_number, r.team, r.lap_number, r.lap_time_s, r.stint, r.compound,
               r.tyre_life, r.position, r.pit_in_time_s IS NOT NULL AS pit_in,
               c.lap_number IS NOT NULL AS is_clean
        FROM raw_laps r
        JOIN (SELECT DISTINCT season, round FROM mart_clean_laps) d USING (season, round)
        LEFT JOIN mart_clean_laps c USING (season, round, driver, lap_number)
    """)
    laps["is_clean"] = laps["is_clean"].astype(bool)
    save(laps, "laps")

    save(q("SELECT season, round, lap_number, sc, vsc, red_flag FROM mart_race_status"), "race_status")

    save(q("""SELECT circuit, MEDIAN(pit_loss_s) AS green_loss_s,
                     quantile_cont(pit_loss_s, 0.25) AS q25_s, quantile_cont(pit_loss_s, 0.75) AS q75_s,
                     COUNT(*) AS stops
              FROM mart_pit_stops
              WHERE NOT under_sc AND NOT under_vsc AND NOT red_flag AND pit_loss_s BETWEEN 5 AND 60
              GROUP BY circuit ORDER BY circuit"""), "pit_loss")

    clean = q("SELECT season, round, driver, lap_time_s, compound, tyre_life, laps_remaining FROM mart_clean_laps")
    models, deg = tyre_rows(races, clean)
    save(models, "tyre_models")
    save(deg, "race_deg")

    sc = [{"circuit": c} | safety_car_model(c).__dict__ for c in sorted(races.circuit.unique())]
    save(pd.DataFrame(sc), "sc_models")
    (OUT / "max_stint.json").write_text(json.dumps(max_stint()))

    print(f"Grading {GRADE_SEASON} (about a minute)...")
    decisions = grade_season(GRADE_SEASON, verbose=False)
    stops = stop_report(decisions)
    stops["forced"] = stops.note.fillna("").str.startswith("check")
    keys = ["season", "round", "driver", "lap"]
    forced = stops.loc[stops.forced, keys].assign(_f=True)
    clean_dec = decisions.merge(forced, on=keys, how="left")
    clean_dec = clean_dec[clean_dec._f.isna()].drop(columns="_f")

    keep = ["season", "round", "circuit", "driver", "team", "lap", "state", "compound", "tyre_age",
            "action", "new_compound", "regret_s", "pit_now_gain_s", "best_option", "note"]
    save(decisions[[c for c in keep if c in decisions.columns]], "decisions")
    save(stops, "stops")
    save(driver_report(clean_dec), "driver_grades")
    save(safety_car_events(clean_dec), "sc_events")

    print(f"Done in {time.time() - t0:.0f} s. Commit app/data/ with the app.")


if __name__ == "__main__":
    main()
