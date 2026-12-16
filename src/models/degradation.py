"""
Per-race lap-time model (moved from notebooks/02_fuel_and_degradation.ipynb).

    lap_time ~ driver + compound + compound x tyre_age + laps_remaining

Fitted separately for each race on clean laps from mart_clean_laps.

Safeguards (added after Barcelona 2025 produced a physically impossible fit):
- compounds with too little data are dropped instead of fitted on noise;
- offsets are measured against the most-used compound (the most stable reference);
- check_tyre_model() flags results that contradict tyre physics.
"""
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from src.simulator.race import DRY, TyreModel

FORMULA = "lap_time_s ~ C(driver) + C(compound) + C(compound):tyre_life + laps_remaining"
MIN_LAPS = 80       # clean laps a compound needs in a race to be modelled
MIN_DRIVERS = 3     # ... from at least this many drivers
MIN_DEG = 0.005     # floor on wear rates: a fitted rate <= 0 isn't physical


def compound_counts(laps: pd.DataFrame) -> pd.DataFrame:
    """Clean laps and drivers per compound, and whether the compound is usable."""
    c = laps.groupby("compound").agg(laps=("lap_time_s", "size"), drivers=("driver", "nunique"))
    c["usable"] = (c.laps >= MIN_LAPS) & (c.drivers >= MIN_DRIVERS)
    return c


def fit_race_model(laps: pd.DataFrame, driver: str | None = None) -> TyreModel:
    """
    Fit the lap-time model on one race's clean laps and return a TyreModel.

    driver: whose baseline pace to use; default = the median driver in the race.
    Compounds without enough data get NaN parameters and are left out of strategies.
    """
    counts = compound_counts(laps)
    usable = [c for c in DRY if c in counts.index and counts.loc[c, "usable"]]
    if len(usable) < 2:
        raise ValueError(f"need two compounds with enough data; got {counts.to_dict('index')}")

    ref = counts.loc[usable, "laps"].idxmax()                 # most-used compound = reference
    data = laps[laps["compound"].isin(usable)].copy()
    data["compound"] = pd.Categorical(data["compound"], categories=[ref] + [c for c in usable if c != ref])

    p = smf.ols(FORMULA, data=data).fit().params

    # baseline pace per driver = intercept + driver effect (reference driver has effect 0)
    drivers = sorted(data["driver"].unique())
    baseline = {d: p["Intercept"] + p.get(f"C(driver)[T.{d}]", 0.0) for d in drivers}
    base = baseline[driver] if driver else float(np.median(list(baseline.values())))

    offset, deg = {}, {}
    for c in DRY:
        if c not in usable:
            offset[c] = deg[c] = np.nan
            continue
        offset[c] = 0.0 if c == ref else float(p[f"C(compound)[T.{c}]"])
        deg[c] = max(float(p[f"C(compound)[{c}]:tyre_life"]), MIN_DEG)

    return TyreModel(base_lap_s=float(base), fuel_s_per_lap=float(p["laps_remaining"]),
                     offset_s=offset, deg_s_per_lap=deg)


def check_tyre_model(tyre: TyreModel) -> list[str]:
    """
    Physics checks. Softer compounds should be faster when fresh and wear faster.
    Returns a list of warnings (empty = passes).
    """
    warnings = []
    cs = tyre.compounds                                       # ordered softest -> hardest
    for soft, hard in zip(cs, cs[1:]):
        if tyre.offset_s[soft] > tyre.offset_s[hard] + 0.1:
            warnings.append(f"{soft} slower than {hard} on fresh tyres "
                            f"({tyre.offset_s[soft] - tyre.offset_s[hard]:+.2f} s)")
        if tyre.deg_s_per_lap[soft] < tyre.deg_s_per_lap[hard] - 0.01:
            warnings.append(f"{soft} wears slower than {hard} "
                            f"({tyre.deg_s_per_lap[soft]:.3f} vs {tyre.deg_s_per_lap[hard]:.3f} s/lap)")
    if not 0.02 <= tyre.fuel_s_per_lap <= 0.12:
        warnings.append(f"fuel effect {tyre.fuel_s_per_lap:.3f} s/lap outside 0.02-0.12")
    return warnings
