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


# ---------------------------------------------------------------- physics-constrained fit

FUEL_RANGE = (0.02, 0.12)     # s/lap per lap of fuel remaining (notebook 02: ~0.051-0.060)


def fit_race_model_physical(laps: pd.DataFrame, driver: str | None = None) -> TyreModel:
    """
    Same model as fit_race_model, but the least-squares fit only considers physically
    sensible tyres. Single-race fits break physics in roughly 30-50% of races in every
    season (notebook 07), because teams choose who runs which compound and when.

    Constraints, for usable compounds ordered softest -> hardest:
      - a fresh softer compound is at least as fast as a harder one
      - a softer compound wears at least as fast (and every wear rate >= MIN_DEG)
      - the fuel effect lies in FUEL_RANGE
    If the free fit already satisfies them, the answer is the same as fit_race_model.
    Otherwise it is the closest physical model; often two compounds come out equal,
    so the simulator treats them as interchangeable rather than trusting an impossible gap.
    """
    from scipy.optimize import lsq_linear

    counts = compound_counts(laps)
    usable = [c for c in DRY if c in counts.index and counts.loc[c, "usable"]]   # softest first
    if len(usable) < 2:
        raise ValueError(f"need two compounds with enough data; got {counts.to_dict('index')}")
    data = laps[laps["compound"].isin(usable)]
    idx = data["compound"].map({c: i for i, c in enumerate(usable)}).to_numpy()
    age = data["tyre_life"].to_numpy(float)
    gaps = len(usable) - 1

    # offset_c = -sum(a_k for k >= idx_c), wear_c = d + sum(e_k for k >= idx_c), hardest has offset 0
    drivers = sorted(data["driver"].unique())
    X_drv = (data["driver"].to_numpy()[:, None] == np.array(drivers)[None, :]).astype(float)
    below = (idx[:, None] <= np.arange(gaps)[None, :]).astype(float)        # compound softer than gap k
    X = np.column_stack([X_drv, -below, age, below * age[:, None],
                         data["laps_remaining"].to_numpy(float)])
    nd = len(drivers)
    lo = np.r_[np.full(nd, -np.inf), np.zeros(gaps), MIN_DEG, np.zeros(gaps), FUEL_RANGE[0]]
    hi = np.r_[np.full(nd, np.inf), np.full(gaps, np.inf), np.inf, np.full(gaps, np.inf), FUEL_RANGE[1]]
    beta = lsq_linear(X, data["lap_time_s"].to_numpy(float), bounds=(lo, hi), method="bvls").x

    baseline = dict(zip(drivers, beta[:nd]))
    a, d, e, fuel = beta[nd:nd + gaps], beta[nd + gaps], beta[nd + gaps + 1:nd + 2 * gaps + 1], beta[-1]
    offset, deg = {}, {}
    for c in DRY:
        if c not in usable:
            offset[c] = deg[c] = np.nan
            continue
        i = usable.index(c)
        offset[c] = -float(a[i:].sum())
        deg[c] = float(d + e[i:].sum())
    base = baseline[driver] if driver else float(np.median(list(baseline.values())))
    return TyreModel(base_lap_s=float(base), fuel_s_per_lap=float(fuel), offset_s=offset, deg_s_per_lap=deg)
