"""
Walk-forward nowcast of the fortnightly crush.

Each forecast is fitted only on fortnights whose official figure was public on the decision date.
"""

from typing import List

import numpy as np
import pandas as pd

from codelib.statistics.historical_probabilities import calculate_exponential_decay_probabilities


def weighted_least_squares(y: np.ndarray, x: np.ndarray, probs: np.ndarray) -> np.ndarray:

    """
    Linear regression under scenario probabilities.

    Parameters
    ----------
    y:
        Dependent variable, shape (T,).
    x:
        Regressors including the constant, shape (T, K).
    probs:
        Scenario probabilities, shape (T,).

    Returns
    -------
    np.ndarray
        Coefficients, shape (K,).
    """

    root = np.sqrt(probs)

    return np.linalg.lstsq(x * root[:, None], y * root, rcond=None)[0]


def walk_forward_nowcast(panel: pd.DataFrame, features: List[str], target: str = "crush",
                         min_obs: int = 24, half_life_days: float = 730.0) -> pd.DataFrame:

    """
    Expanding-window nowcast with exponentially decaying probabilities.

    Parameters
    ----------
    panel:
        One row per fortnight with the target, the features, and the columns ``decision_date`` (when
        the forecast is made) and ``release_date`` (when the target becomes public).
    features:
        Names of the regressors. A constant is added.
    target:
        Name of the variable to forecast.
    min_obs:
        Smallest number of published fortnights needed to make a forecast.
    half_life_days:
        Half-life of the probabilities given to past observations.

    Returns
    -------
    pd.DataFrame
        Columns ``estimate`` and ``sigma``, the latter being the weighted standard deviation of the
        past out-of-sample errors.
    """

    out = pd.DataFrame(index=panel.index, columns=["estimate", "sigma"], dtype=float)
    complete = panel[features].notna().all(axis=1)

    for idx, row in panel[complete].iterrows():
        known = panel[complete & panel[target].notna() & (panel["release_date"] < row["decision_date"])]
        if len(known) < min_obs:
            continue

        age = (known["release_date"] - row["decision_date"]).dt.days.to_numpy(dtype=float)
        probs = calculate_exponential_decay_probabilities(0.0, age, half_life_days)
        x = np.column_stack([np.ones(len(known)), known[features].to_numpy(dtype=float)])
        beta = weighted_least_squares(known[target].to_numpy(dtype=float), x, probs)
        out.loc[idx, "estimate"] = beta[0] + row[features].to_numpy(dtype=float) @ beta[1:]

        past = out.loc[known.index, "estimate"].notna().to_numpy()
        if past.sum() >= 8:
            errors = (known[target] - out.loc[known.index, "estimate"]).to_numpy(dtype=float)[past]
            weights = probs[past] / probs[past].sum()
            out.loc[idx, "sigma"] = np.sqrt(np.sum(weights * errors ** 2))

    return out
