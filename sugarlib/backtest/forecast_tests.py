"""
Tests of whether one forecast is really better than another, for few and overlapping observations.
"""

from itertools import product

import numpy as np
import pandas as pd
from scipy import stats


def log_error(actual: pd.Series, forecast: pd.Series) -> pd.Series:

    return np.log(actual / forecast)


def season_losses(table: pd.DataFrame, columns) -> pd.DataFrame:

    """
    Mean squared log error per season. Forecasts of one season share the same outcome, so a season counts once.
    """

    done = table.dropna(subset=["final"])

    return pd.DataFrame({c: (log_error(done.final, done[c])**2).groupby(done.season).mean() for c in columns})


def sign_flip_p_value(gain: np.ndarray) -> float:

    """
    One-sided p-value of a positive mean gain. Under the null each season's gain could as well have had
    the opposite sign, so the observed mean is compared with all 2^n sign patterns, or with 100,000 random
    ones above 15 seasons.
    """

    gain = np.asarray(gain)
    if len(gain) <= 15:
        signs = np.array(list(product([1, -1], repeat=len(gain))))
    else:
        signs = np.random.default_rng(0).choice([1, -1], size=(100_000, len(gain)))

    return float((signs @ gain >= gain.sum() - 1e-12).mean())


def diebold_mariano(loss_benchmark: pd.Series, loss_model: pd.Series, horizon: int) -> tuple[float, float]:

    """
    Diebold-Mariano statistic with the small-sample correction of Harvey, Leybourne and Newbold and the
    one-sided p-value that the model is better. Bartlett weights keep the variance positive.
    """

    gain = np.asarray(loss_benchmark - loss_model)
    n, centred = len(gain), gain - gain.mean()
    lags = max(horizon - 1, int(np.floor(4 * (n / 100)**(2 / 9))))
    variance = centred @ centred / n
    for lag in range(1, lags + 1):
        variance += 2 * (1 - lag / (lags + 1)) * (centred[lag:] @ centred[:-lag]) / n
    correction = np.sqrt((n + 1 - 2 * horizon + horizon * (horizon - 1) / n) / n)
    statistic = gain.mean() / np.sqrt(variance / n) * correction

    return float(statistic), float(stats.t.sf(statistic, n - 1))


def holm(p_values: dict) -> dict:

    """
    Holm's correction for testing several claims at once.
    """

    order, adjusted, highest = sorted(p_values, key=p_values.get), {}, 0.0
    for rank, name in enumerate(order):
        highest = max(highest, min(1.0, (len(order) - rank) * p_values[name]))
        adjusted[name] = highest

    return adjusted


def error_band(errors: pd.DataFrame, origin: pd.Timestamp, half_life: float = 60, level: float = 0.8) -> tuple:

    """
    Band around a forecast from the errors that were known at `origin`, weighted by exponential decay
    probabilities. `errors` has the columns target and error.
    """

    past = errors[errors.target <= origin].sort_values("error")
    age = (origin.to_period("M").ordinal - past.target.dt.to_period("M").map(lambda p: p.ordinal)).values
    weights = 0.5**(age / half_life)
    cumulative = (np.cumsum(weights) - weights / 2) / weights.sum()

    return tuple(np.interp([(1 - level) / 2, (1 + level) / 2], cumulative, past.error.values))
