"""
Performance and inference for a strategy with few, irregular trades.
"""

import numpy as np
import pandas as pd
from scipy import stats

from codelib.portfolio_optimization.risk_metrics import (calculate_conditional_value_at_risk, calculate_value_at_risk,
                                                         maxdrawdown)
from codelib.statistics.moments import calculate_kurtosis, calculate_mean, calculate_skewness, calculate_std


def summarise_trades(trades: pd.DataFrame, events_per_year: float) -> pd.Series:

    """
    Summary of a backtest. The Sharpe ratio is computed over all releases, traded or not.

    Parameters
    ----------
    trades:
        Output of ``run_backtest``.
    events_per_year:
        Number of releases per year, used to annualise.

    Returns
    -------
    pd.Series
    """

    returns = trades["net_return"].to_numpy(dtype=float)
    active = trades.loc[trades["position"] != 0.0, "net_return"].to_numpy(dtype=float)
    wealth = np.concatenate([[1.0], np.cumprod(1.0 + returns)])
    enough = len(active) > 2

    return pd.Series({
        "releases": len(returns),
        "trades": len(active),
        "hit_rate": np.mean(active > 0.0) if len(active) else np.nan,
        "mean_trade": calculate_mean(active) if len(active) else np.nan,
        "t_stat": stats.ttest_1samp(active, 0.0).statistic if enough else np.nan,
        "total_return": wealth[-1] - 1.0,
        "sharpe": calculate_mean(returns) / calculate_std(returns) * np.sqrt(events_per_year)
        if returns.std() > 0.0 else np.nan,
        "max_drawdown": maxdrawdown(wealth),
        "var_5": calculate_value_at_risk(active, 0.05) if enough else np.nan,
        "cvar_5": calculate_conditional_value_at_risk(active, 0.05) if enough else np.nan,
        "skewness": calculate_skewness(active) if enough else np.nan,
        "excess_kurtosis": calculate_kurtosis(active) if enough else np.nan,
    })


def bootstrap_mean(x: np.ndarray, num_sim: int = 10_000, level: float = 0.95, seed: int = 99) -> tuple:

    """
    Percentile bootstrap interval for the mean.
    """

    x = np.asarray(x, dtype=float)
    draws = np.random.default_rng(seed).choice(x, size=(num_sim, len(x)), replace=True).mean(axis=1)
    tail = (1.0 - level) / 2.0

    return tuple(np.quantile(draws, [tail, 1.0 - tail]))


def permutation_p_value(position: np.ndarray, gross_return: np.ndarray, num_sim: int = 10_000,
                        seed: int = 99) -> float:

    """
    One-sided p-value of the mean gross P&L against randomly re-timed signals.

    The positions are shuffled across releases, which keeps the number of longs and shorts and
    therefore any drift in the price.
    """

    position, gross_return = np.asarray(position, dtype=float), np.asarray(gross_return, dtype=float)
    rng = np.random.default_rng(seed)
    actual = np.mean(position * gross_return)
    simulated = np.array([np.mean(rng.permutation(position) * gross_return) for _ in range(num_sim)])

    return float((1 + np.sum(simulated >= actual)) / (num_sim + 1))


def deflated_sharpe_ratio(returns: np.ndarray, trial_sharpes: np.ndarray) -> float:

    """
    Probability that the true Sharpe ratio is positive after accounting for the number of
    specifications tried (Bailey and Lopez de Prado, 2014).

    Parameters
    ----------
    returns:
        Per-release returns of the chosen specification.
    trial_sharpes:
        Per-release Sharpe ratios of every specification tried.

    Returns
    -------
    float
    """

    returns = np.asarray(returns, dtype=float)
    trial_sharpes = np.asarray(trial_sharpes, dtype=float)
    n = len(trial_sharpes)
    sharpe = returns.mean() / returns.std()

    benchmark = 0.0
    if n > 1:
        euler = 0.5772156649
        benchmark = trial_sharpes.std(ddof=1) * ((1.0 - euler) * stats.norm.ppf(1.0 - 1.0 / n)
                                                 + euler * stats.norm.ppf(1.0 - 1.0 / (n * np.e)))

    variance = 1.0 - stats.skew(returns) * sharpe + (stats.kurtosis(returns, fisher=False) - 1.0) / 4.0 * sharpe ** 2

    return float(stats.norm.cdf((sharpe - benchmark) * np.sqrt(len(returns) - 1.0) / np.sqrt(variance)))
