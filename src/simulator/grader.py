"""
Strategy grader: was each pit-wall call a good one, given only what was known at the time?

On every lap, a driver's team makes one decision: pit now (onto which compound) or stay out.
For each option we compute the expected time for the rest of the race, using only
information available on that lap:
  - the car's current tyre (compound, age) and the compounds already used (two-compound rule)
  - whether a Safety Car / VSC is out on this lap
  - a probabilistic model of future Safety Cars (no knowledge of when they actually came)
and assuming the best plan is followed afterwards.

    regret = expected time of the option taken - expected time of the best option

Summed over a race, regrets add up to the expected time lost to strategy calls
(the performance-difference identity from decision theory). That means a stop made
too late is charged on the laps the car stayed out, not only on the stop lap.

Modelling notes and limitations:
  - The tyre model is fitted on the race itself, with physics constraints
    (src/models/degradation.py: fit_race_model_physical). It stands in for what teams learn about
    their tyres in practice long runs; pre-race models don't transfer to 2026 (notebook 03).
  - Future Safety Cars are a Markov chain matching src/simulator/monte_carlo.py, with rates
    estimated WITHOUT the race being graded.
  - Plans are open-loop (the best fixed plan from each lap), each new set is assumed new,
    and there is no traffic, track position, undercut or team orders.
  - Expected costs drop every term that is the same for all plans (base pace, fuel,
    Safety Car lap times), so values are differences, not race times.
"""
from dataclasses import dataclass, field

import duckdb
import numpy as np
import pandas as pd

from src.config import DB_PATH
from src.simulator import race
from src.simulator.monte_carlo import SafetyCarModel
from src.simulator.race import GREEN, SC, SHORT, VSC, TyreModel

MAX_TOTAL_STOPS = 3
MAX_FUTURE_STOPS = 2           # plans considered from any lap: up to 2 more stops
STINT_SLACK = 3                # the current set may run this many laps past the longest stints seen
FORCED_STOP_S = 8.0            # stops this costly are flagged: possibly damage / puncture
NOT_GRADED = {"Monaco": "strategy there is about track position, which this grader does not model"}
GRADE_BANDS = [(0.5, "A"), (1.5, "B"), (3.0, "C"), (6.0, "D")]      # regret (s) -> grade; worse = F


def letter(regret_s: float) -> str:
    if not np.isfinite(regret_s):
        return "-"
    for limit, g in GRADE_BANDS:
        if regret_s < limit:
            return g
    return "F"


# ---------------------------------------------------------------- future Safety Cars

def _transition(scm: SafetyCarModel) -> np.ndarray:
    """Lap-to-lap transition matrix between GREEN / SC / VSC (same process as sample_lap_states)."""
    rs, rv = scm.sc_rate, scm.vsc_rate
    free = np.array([1 - rs - rv, rs, rv])                   # next lap if nothing is running
    keep_sc, keep_vsc = 1 - 1 / scm.sc_mean_laps, 1 - 1 / scm.vsc_mean_laps
    T = np.zeros((3, 3))
    T[GREEN] = free
    T[SC] = (1 - keep_sc) * free
    T[SC, SC] += keep_sc
    T[VSC] = (1 - keep_vsc) * free
    T[VSC, VSC] += keep_vsc
    return T


def green_probs(race_laps: int, lap: int, state_now: int, scm: SafetyCarModel) -> np.ndarray:
    """P(lap t is green | state of `lap` is known), for t = lap..race_laps. Index = lap number."""
    g = np.zeros(race_laps + 1)
    p = np.zeros(3)
    p[state_now] = 1.0
    g[lap] = p[GREEN]
    T = _transition(scm)
    for t in range(lap + 1, race_laps + 1):
        p = p @ T
        g[t] = p[GREEN]
    return g


# ---------------------------------------------------------------- one decision

@dataclass
class RaceContext:
    tyre: TyreModel
    scm: SafetyCarModel
    pit_loss_s: float
    lap_state: np.ndarray                    # actual GREEN / SC / VSC of each lap (index lap - 1)
    max_stint: dict = field(default_factory=dict)
    min_stint: int = 5


def _plan_text(lap, plan):
    if not plan:
        return "stay out, no more stops"
    first = "pit now" if plan[0][0] == lap else f"pit lap {plan[0][0]}"
    txt = f"{first} -> {plan[0][1]}"
    if len(plan) > 1:
        txt += f", lap {plan[1][0]} -> {plan[1][1]}"
    return txt


def evaluate(ctx: RaceContext, lap: int, compound: str, age: int, used: frozenset,
             race_laps: int, stops_done: int = 0) -> dict | None:
    """
    Expected remaining cost of each option at `lap` (the car is on `compound`, `age` laps old).

    Returns {"stay": cost, "pit": {compound: cost}, "best": cost, "best_plan": text}
    or None if the current compound is not in the tyre model. Infeasible options are inf.
    """
    tyre, N, L, mn = ctx.tyre, race_laps, lap, ctx.min_stint
    comps = tyre.compounds
    if compound not in comps:
        return None
    off, deg = tyre.offset_s, tyre.deg_s_per_lap
    lim = {x: ctx.max_stint.get(x, N) for x in comps}
    lim_cur = max(lim[compound], age + STINT_SLACK)
    budget = min(MAX_FUTURE_STOPS, MAX_TOTAL_STOPS - stops_done)

    g = green_probs(N, L, int(ctx.lap_state[L - 1]), ctx.scm)
    t = np.arange(N + 1)
    G, H = np.cumsum(g), np.cumsum(g * t)
    f = race.SC_PIT_FACTOR                                   # read at call time (sensitivity runs)
    pit = ctx.pit_loss_s * (g + f * (1 - g))

    def stint(x, s, e, age_s):
        """Expected tyre cost of compound x on laps s..e, age_s on lap s (arrays allowed)."""
        sg, sh = G[e] - G[s - 1], H[e] - H[s - 1]
        return off[x] * sg + deg[x] * (sh + (age_s - s) * sg)

    plans = []                                               # (cost, plan)
    if len(used) >= 2 and age + N - L <= lim_cur:
        plans.append((float(stint(compound, L, N, age)), []))

    p = np.arange(L, N - mn + 1)                             # first pit lap candidates
    pit_now = {y: np.inf for y in comps}
    if budget >= 1 and p.size:
        head = stint(compound, L, p, age) + pit[p]
        head = np.where(age + p - L <= lim_cur, head, np.inf)
        for y in comps:
            if budget >= 1 and len(used | {y}) >= 2:         # one more stop
                n = N - p
                c1 = np.where((n >= mn) & (n <= lim[y]), head + stint(y, p + 1, N, 1), np.inf)
                for i in np.flatnonzero(np.isfinite(c1)):
                    plans.append((float(c1[i]), [(int(p[i]), y)]))
            if budget >= 2:                                  # two more stops
                q = np.arange(L + 1, N + 1)
                P, Q = p[:, None], q[None, :]
                for z in comps:
                    if len(used | {y, z}) < 2:
                        continue
                    ok = ((Q - P >= mn) & (Q - P <= lim[y]) & (N - Q >= mn) & (N - Q <= lim[z]))
                    if not ok.any():
                        continue
                    Qs = np.where(ok, Q, P + 1)              # keep indices valid where masked
                    M = stint(y, P + 1, Qs, 1) + pit[Qs] + stint(z, Qs + 1, N, 1)
                    M = np.where(ok, M, np.inf)
                    j = M.argmin(axis=1)
                    c2 = head + M[np.arange(len(p)), j]
                    for i in np.flatnonzero(np.isfinite(c2)):
                        plans.append((float(c2[i]), [(int(p[i]), y), (int(q[j[i]]), z)]))

    if not plans:
        return {"stay": np.inf, "pit": pit_now, "best": np.inf, "best_plan": "no feasible plan"}

    stay = min((c for c, pl in plans if not pl or pl[0][0] > L), default=np.inf)
    for c, pl in plans:
        if pl and pl[0][0] == L and c < pit_now[pl[0][1]]:
            pit_now[pl[0][1]] = c
    best_cost, best_plan = min(plans, key=lambda cp: cp[0])
    return {"stay": stay, "pit": pit_now, "best": best_cost, "best_plan": _plan_text(L, best_plan)}


def expected_plan_cost(ctx: RaceContext, lap: int, compound: str, age: int,
                       race_laps: int, plan: list) -> float:
    """Slow lap-by-lap version of the cost of one plan [(pit_lap, compound), ...] (used in tests)."""
    g = green_probs(race_laps, lap, int(ctx.lap_state[lap - 1]), ctx.scm)
    pits = dict(plan)
    cost, c, a = 0.0, compound, age
    for t in range(lap, race_laps + 1):
        cost += g[t] * (ctx.tyre.offset_s[c] + ctx.tyre.deg_s_per_lap[c] * a)
        if t in pits:
            cost += ctx.pit_loss_s * (g[t] + race.SC_PIT_FACTOR * (1 - g[t]))
            c, a = pits[t], 1
        else:
            a += 1
    return cost


# ---------------------------------------------------------------- one driver, every lap

def grade_driver(ctx: RaceContext, laps: pd.DataFrame, race_laps: int,
                 red_flag_laps: frozenset = frozenset(), cache: dict | None = None) -> pd.DataFrame:
    """
    laps: one driver's laps with lap_number, stint, compound, tyre_life.
    Returns one row per decision lap with the action taken, its regret and the best option.
    """
    cache = {} if cache is None else cache
    laps = laps.sort_values("lap_number").set_index("lap_number")
    rows, used, stops = [], set(), 0
    for L in laps.index:
        if L + 1 not in laps.index or L >= race_laps:
            break
        now, nxt = laps.loc[L], laps.loc[L + 1]
        if now.compound in race.DRY:
            used.add(now.compound)
        if pd.isna(now.stint) or pd.isna(nxt.stint) or pd.isna(now.tyre_life):
            continue
        pitted = nxt.stint != now.stint
        row = {"lap": L, "state": int(ctx.lap_state[L - 1]), "compound": now.compound,
               "tyre_age": int(now.tyre_life), "action": "pit" if pitted else "stay",
               "new_compound": nxt.compound if pitted else None, "stops_before": stops}
        if L in red_flag_laps or L + 1 in red_flag_laps:
            row["note"] = "red flag (free tyre change)" if pitted else "red flag"
        elif now.compound not in race.DRY:
            row["note"] = "not on a dry tyre"
        else:
            key = (L, row["state"], now.compound, row["tyre_age"], frozenset(used), stops)
            if key not in cache:
                cache[key] = evaluate(ctx, L, now.compound, row["tyre_age"], frozenset(used),
                                      race_laps, stops)
            ev = cache[key]
            if ev is None:
                row["note"] = f"{now.compound} not in the tyre model"
            else:
                taken = ev["pit"].get(nxt.compound, np.nan) if pitted else ev["stay"]
                regret = taken - ev["best"]
                row.update(regret_s=regret if np.isfinite(regret) else np.nan,
                           best_option=ev["best_plan"],
                           pit_now_gain_s=ev["stay"] - min(ev["pit"].values()))
                if not np.isfinite(regret):
                    row["note"] = "outside the model's range"
        rows.append(row)
        if pitted:
            stops += 1
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- whole races, from the warehouse

def _q(sql, params=None):
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        return con.execute(sql, params or []).df()


def grade_race(season: int, rnd: int, verbose: bool = True) -> pd.DataFrame:
    """Grade every decision lap of every classified driver in one race."""
    from src.models.degradation import check_tyre_model, fit_race_model, fit_race_model_physical
    from src.simulator.params import green_pit_loss, max_stint, safety_car_model

    status = _q("SELECT * FROM mart_race_status WHERE season = ? AND round = ? ORDER BY lap_number",
                [season, rnd])
    if status.empty:
        return pd.DataFrame()
    circuit, race_laps = status.circuit.iloc[0], int(status.race_laps.iloc[0])
    if circuit in NOT_GRADED:
        if verbose:
            print(f"  {season} R{rnd:>2} {circuit:<15} not graded: {NOT_GRADED[circuit]}")
        return pd.DataFrame()
    clean = _q("SELECT * FROM mart_clean_laps WHERE season = ? AND round = ?", [season, rnd])
    laps = _q("""SELECT driver, team, lap_number, stint, compound, tyre_life
                 FROM raw_laps WHERE season = ? AND round = ?""", [season, rnd])

    try:
        tyre = fit_race_model_physical(clean)
        free_fit_issues = check_tyre_model(fit_race_model(clean))
    except ValueError as e:
        if verbose:
            print(f"  {season} R{rnd} {circuit}: skipped ({e})")
        return pd.DataFrame()

    state = np.full(race_laps, GREEN)
    by_lap = status.set_index("lap_number")
    for lap in by_lap.index:
        if 1 <= lap <= race_laps:
            state[lap - 1] = SC if by_lap.at[lap, "sc"] else VSC if by_lap.at[lap, "vsc"] else GREEN
    ctx = RaceContext(tyre=tyre, scm=safety_car_model(circuit, exclude=(season, rnd)),
                      pit_loss_s=green_pit_loss(circuit), lap_state=state, max_stint=max_stint())
    red = frozenset(by_lap.index[by_lap.red_flag])
    warnings = "; ".join(check_tyre_model(tyre))
    constrained = bool(free_fit_issues)

    out, cache = [], {}
    for driver, d in laps.groupby("driver"):
        n = int(d.lap_number.max())
        if n < race_laps - 3:                                 # did not finish
            continue
        g = grade_driver(ctx, d, n, red, cache)
        if g.empty:
            continue
        out.append(g.assign(driver=driver, team=d.team.iloc[0]))
    if not out:
        return pd.DataFrame()
    res = pd.concat(out, ignore_index=True).assign(season=season, round=rnd, circuit=circuit,
                                                   race_laps=race_laps, model_warnings=warnings,
                                                   physics_constrained=constrained)
    if verbose:
        tag = "  [physics constraints applied]" if constrained else ""
        print(f"  {season} R{rnd:>2} {circuit:<15} {res.driver.nunique()} drivers, "
              f"{(res.action == 'pit').sum()} stops{tag}" + (f"  [model: {warnings}]" if warnings else ""))
    return res


def grade_season(season: int, verbose: bool = True) -> pd.DataFrame:
    races = _q("SELECT DISTINCT round FROM mart_clean_laps WHERE season = ? ORDER BY round", [season])
    parts = [grade_race(season, int(r), verbose) for r in races["round"]]
    return pd.concat([p for p in parts if not p.empty], ignore_index=True)


# ---------------------------------------------------------------- summaries

def stop_report(decisions: pd.DataFrame) -> pd.DataFrame:
    """
    One row per pit stop. A stop's cost = regret of the stop itself (too early / wrong tyre)
    + regret of staying out on the laps before it in that stint (too late, missed Safety Car).
    """
    rows = []
    keys = ["season", "round", "circuit", "driver", "team"]
    for k, d in decisions.groupby(keys):
        d = d.sort_values("lap")
        start = 1
        for _, s in d[d.action == "pit"].iterrows():
            stint = d[(d.lap >= start) & (d.lap < s.lap) & (d.action == "stay")]
            stay_cost = stint.regret_s.sum(min_count=1)
            stay_cost = 0.0 if pd.isna(stay_cost) else stay_cost
            total = s.regret_s + stay_cost
            rows.append(dict(zip(keys, k)) | {
                "lap": s.lap, "change": f"{SHORT.get(s.compound, '?')}{s.tyre_age}->{SHORT.get(s.new_compound, '?')}",
                "under": {GREEN: "green", SC: "SC", VSC: "VSC"}[s.state],
                "stop_regret_s": s.regret_s, "stayed_out_regret_s": stay_cost, "cost_s": total,
                "grade": letter(total), "best_option_at_stop": s.get("best_option"),
                "note": s.get("note") if isinstance(s.get("note"), str)
                        else ("check: possibly forced (damage/puncture)" if s.regret_s >= FORCED_STOP_S else ""),
            })
            start = s.lap + 1
    return pd.DataFrame(rows)


def driver_report(decisions: pd.DataFrame) -> pd.DataFrame:
    """Total expected time lost to strategy calls, per driver per race."""
    g = decisions.groupby(["season", "round", "circuit", "driver", "team"])
    out = g.agg(stops=("action", lambda a: int((a == "pit").sum())),
                strategy_cost_s=("regret_s", "sum"),
                worst_call_s=("regret_s", "max")).reset_index()
    out["grade"] = out.strategy_cost_s.map(letter)
    return out.sort_values(["season", "round", "strategy_cost_s"])


def missed_safety_cars(decisions: pd.DataFrame, min_gain_s: float = 1.0) -> pd.DataFrame:
    """Laps under SC/VSC where a driver stayed out although pitting was clearly better."""
    m = decisions[(decisions.state != GREEN) & (decisions.action == "stay")
                  & (decisions.pit_now_gain_s >= min_gain_s)]
    return m[["season", "round", "circuit", "driver", "team", "lap", "compound", "tyre_age",
              "pit_now_gain_s", "regret_s", "best_option"]].sort_values("regret_s", ascending=False)


def safety_car_events(decisions: pd.DataFrame, min_cost_s: float = 1.0, herd_share: float = 0.75) -> pd.DataFrame:
    """
    One row per (driver, SC/VSC period) in which the driver stayed out, with the summed regret.
    `herd` marks periods where most of the graded field also stayed out: those usually reflect
    track position (not modelled) rather than a team error.
    """
    n = decisions[(decisions.state != GREEN) & (decisions.action == "stay")].sort_values(
        ["season", "round", "driver", "lap"]).copy()
    if n.empty:
        return pd.DataFrame()
    n["period"] = n.groupby(["season", "round", "driver"]).lap.diff().ne(1).cumsum()
    ev = (n.groupby(["season", "round", "circuit", "driver", "team", "period"])
           .agg(first_lap=("lap", "min"), laps=("lap", "size"), cost_s=("regret_s", "sum"))
           .reset_index())
    ev["cars_staying_out"] = ev.groupby(["season", "round", "first_lap"]).driver.transform("count")
    field = decisions.groupby(["season", "round"]).driver.nunique().rename("field")
    ev = ev.merge(field, on=["season", "round"])
    ev["share_staying"] = ev.cars_staying_out / ev.field
    ev["herd"] = ev.share_staying >= herd_share
    return ev[ev.cost_s >= min_cost_s].sort_values("cost_s", ascending=False).drop(columns="period")
