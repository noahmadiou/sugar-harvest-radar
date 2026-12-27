"""
Nowcast of the crush from rain, running mills and radar, and its combination with the analyst consensus.

Mills stop when the fields are too wet for the harvesters, so rain explains most of the change from one
fortnight to the next. How many of them are open matters at the start and the end of the season.
All settings were chosen on 2016 to 2019 only.
"""

import numpy as np
import pandas as pd
from scipy.interpolate import BSpline

from codelib.statistics.historical_probabilities import calculate_exponential_decay_probabilities
from sugarlib.fortnights import fortnight_start

CARRY, CARRY_SEASON = 0.5, 0.15   # share of the water left after a day, higher in the cool months
HALF_LOSS_MM = 5.0                # water at which half of the day is lost
NUM_SPLINES, SMOOTHNESS = 8, 0.01
HALF_LIFE_DAYS = 1460.0
POWER_SHRINKAGE, MIN_POWER_FORTNIGHTS = 0.001, 20
PRIOR_WEIGHT, PRIOR_REPORTS, PRIOR_GAP_MT = 0.25, 10, 3.0


def lost_share(rain: np.ndarray, days: pd.DatetimeIndex, weights: np.ndarray) -> np.ndarray:

    """
    Share of the region's harvest capacity lost to wet fields on each day.

    Parameters
    ----------
    rain:
        Daily rainfall in mm, shape (days, cells).
    days:
        Dates of the rows.
    weights:
        Share of the cane per cell.
    """

    carry = CARRY + CARRY_SEASON * np.cos(2 * np.pi * (days.dayofyear.to_numpy() - 172) / 365.25)
    water, out = np.zeros(rain.shape[1]), np.empty(len(days))
    for t, today in enumerate(np.nan_to_num(rain)):
        water = today + carry[t] * water
        out[t] = (water / (water + HALF_LOSS_MM)) @ weights

    return out


def season_curve(ends: pd.DatetimeIndex) -> np.ndarray:

    """
    Cubic spline basis over the 16 fortnights from April to November.
    """

    phase = (ends.month - 4) * 2 + (ends.day > 15)
    knots = np.r_[[0] * 3, np.linspace(0, 15, NUM_SPLINES - 2), [15] * 3]

    return BSpline.design_matrix(np.clip(phase.to_numpy(dtype=float), 0, 15 - 1e-9), knots, 3).toarray()


def previous_misses(residual: np.ndarray, years: np.ndarray, i: int) -> list:

    """
    Residuals of the two preceding fortnights of the same season, zero where not yet published.
    """

    return [residual[i - k] if i >= k and years[i - k] == years[i] and np.isfinite(residual[i - k]) else 0.0
            for k in (1, 2)]


def fill_gaps(x: np.ndarray, power: np.ndarray, known: np.ndarray, probs: np.ndarray,
              penalty: np.ndarray) -> np.ndarray:

    """
    Replaces missing power by the value the other variables imply, so a gap leaves the forecast unchanged.
    """

    filled = power.copy()
    for column in range(power.shape[1]):
        seen = np.isfinite(power[known, column])
        if seen.sum() < MIN_POWER_FORTNIGHTS:
            filled[:, column] = 0.0
            continue
        a, w = x[known[seen]], probs[seen]
        beta = np.linalg.solve(a.T @ (a * w[:, None]) + penalty * w.sum(), a.T @ (w * power[known[seen], column]))
        missing = ~np.isfinite(power[:, column])
        filled[missing, column] = x[missing] @ beta

    return filled


def rain_nowcast(table: pd.DataFrame, use_radar: bool = True, use_mills: bool = False, use_power: bool = False,
                 first_year: int = 2016) -> pd.DataFrame:

    """
    Walk-forward nowcast from the season, lost days, radar and the last published misses.

    Parameters
    ----------
    table:
        One row per fortnight, indexed by its last day, with ``crush``, ``lost`` (average lost share),
        ``cut_share`` (radar), ``release_date`` and ``decision_date``.
    use_radar:
        Adds the radar cut share as a regressor.
    use_mills:
        Adds the expected share of running mills, column ``mills``.
    use_power:
        Adds the electricity of the mills, columns ``power_mills`` and ``power_states``.
    first_year:
        First season to forecast.

    Returns
    -------
    pd.DataFrame
        ``estimate`` in Mt and ``sigma``, the weighted size of the past out-of-sample errors since 2017.
    """

    ends, years = table.index, table.index.year.to_numpy()
    num_days = np.array([(e - fortnight_start(e)).days + 1.0 for e in ends])
    rate, release = table["crush"].to_numpy() / num_days, table["release_date"]
    x = np.column_stack([season_curve(ends), table["lost"]])
    if use_mills:
        x = np.column_stack([x, table["mills"]])
    if use_radar:
        seen = table["cut_share"].notna().to_numpy()
        x = np.column_stack([x, 10 * table["cut_share"].fillna(0.0), seen])

    base = x.shape[1]
    power = table[["power_mills", "power_states"]].to_numpy(dtype=float) if use_power else np.empty((len(ends), 0))
    bend = np.diff(np.eye(NUM_SPLINES), 2, axis=0)
    penalty = 1e-6 * np.eye(base + power.shape[1])
    penalty[base:, base:] += POWER_SHRINKAGE * np.eye(power.shape[1])
    penalty[:NUM_SPLINES, :NUM_SPLINES] += SMOOTHNESS * bend.T @ bend
    out = pd.DataFrame(index=ends, columns=["estimate", "sigma"], dtype=float)

    for i in np.flatnonzero(years >= first_year):
        decision = table["decision_date"].iloc[i]
        public = (release < decision).to_numpy() & (np.arange(len(ends)) < i) & np.isfinite(rate)
        known = np.flatnonzero(public)
        age = (release.iloc[known] - decision).dt.days.to_numpy(dtype=float)
        probs = calculate_exponential_decay_probabilities(0.0, age, HALF_LIFE_DAYS)
        z = np.column_stack([x, fill_gaps(x, power, known, probs, penalty[:base, :base])])
        a = z[known]
        beta = np.linalg.solve(a.T @ (a * probs[:, None]) + penalty, a.T @ (probs * rate[known]))

        residual = np.full(len(ends), np.nan)
        residual[known] = rate[known] - a @ beta
        lags = np.array([previous_misses(residual, years, j) for j in known])
        use = lags[:, 0] != 0
        g, w = lags[use], probs[use]
        persistence = np.linalg.solve(g.T @ (g * w[:, None]) + 1e-3 * np.eye(2), g.T @ (w * residual[known][use]))
        out.iloc[i, 0] = (z[i] @ beta + np.dot(previous_misses(residual, years, i), persistence)) * num_days[i]

        past = known[years[known] >= 2017]
        if len(past) >= 8:
            w = 0.5 ** ((decision - release.iloc[past]).dt.days.to_numpy() / 730.0)
            errors = out["estimate"].iloc[past].to_numpy() - table["crush"].iloc[past].to_numpy()
            out.iloc[i, 1] = np.sqrt(w @ errors ** 2 / w.sum())

    return out


def blend_with_consensus(table: pd.DataFrame) -> pd.DataFrame:

    """
    Moves the consensus part of the way towards the nowcast.

    The step starts at a quarter of the gap and is updated by a regression of past surprises on past
    gaps. The starting value counts as much as ten reports.

    Parameters
    ----------
    table:
        Needs ``estimate``, ``consensus``, ``crush``, ``release_date`` and ``decision_date``.
    """

    gap, surprise = table["estimate"] - table["consensus"], table["crush"] - table["consensus"]
    prior = PRIOR_REPORTS * PRIOR_GAP_MT ** 2
    out = pd.DataFrame(index=table.index, columns=["blend", "weight"], dtype=float)
    for end in table.index[gap.notna()]:
        past = (table["release_date"] < table.loc[end, "decision_date"]) & (table.index < end) \
            & gap.notna() & surprise.notna()
        weight = (PRIOR_WEIGHT * prior + (gap * surprise)[past].sum()) / (prior + (gap ** 2)[past].sum())
        out.loc[end] = table.loc[end, "consensus"] + weight * gap[end], weight

    return out
