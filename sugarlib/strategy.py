"""
The strategy in one call, so that every robustness check runs exactly the same code.
"""

import numpy as np
import pandas as pd

from sugarlib.backtest.engine import CostModel, run_backtest, trading_signal
from sugarlib.models.nowcast import walk_forward_nowcast

MODELS = {
    "Seasonal + last report": ["seasonal", "last_anomaly"],
    "Radar only": ["radar"],
    "Seasonal + last report + radar": ["seasonal", "last_anomaly", "radar"],
}
MAIN_MODEL = "Seasonal + last report + radar"
THRESHOLD = 0.5            # deviation from consensus, in forecast standard deviations, that counts as clear
MIN_GAP_MT = 1.0           # in the accuracy simulation, a gap below this never counts as clear
EVENTS_PER_YEAR = 9.0      # releases with a known consensus per year


def run_strategy(panel: pd.DataFrame, prices: pd.DataFrame, model: str = MAIN_MODEL, threshold: float = THRESHOLD,
                 costs: CostModel = CostModel(), entry_lag: int = 1, exit_lag: int = 0) -> pd.DataFrame:

    """
    Nowcast, signal and backtest for all releases with a consensus that was known at entry.
    """

    forecast = walk_forward_nowcast(panel, MODELS[model])

    return trade_forecast(panel, forecast, prices, threshold, costs, entry_lag, exit_lag)


def trade_forecast(panel: pd.DataFrame, forecast: pd.DataFrame, prices: pd.DataFrame, threshold: float = THRESHOLD,
                   costs: CostModel = CostModel(), entry_lag: int = 1, exit_lag: int = 0) -> pd.DataFrame:

    """
    Signal and backtest for any forecast with the columns ``estimate`` and ``sigma``.
    """

    events = panel.join(forecast[["estimate", "sigma"]])
    events = events[events["tradable"] & events["crush"].notna() & events["sigma"].notna()].copy()
    events["signal"] = trading_signal(events["estimate"], events["consensus"], events["sigma"], threshold)

    return run_backtest(events, prices, costs, entry_lag, exit_lag)


def simulate_accuracy(events: pd.DataFrame, error_sd: float, threshold: float = THRESHOLD, num_sim: int = 5000,
                      seed: int = 99) -> np.ndarray:

    """
    Average net return per trade if the crush estimate had independent errors of a given size.

    Parameters
    ----------
    events:
        Output of ``run_strategy``.
    error_sd:
        Standard deviation of the estimate's error in Mt.
    threshold:
        As in ``trading_signal``.

    Returns
    -------
    np.ndarray
        One average per simulation. Simulations without trades are left out.
    """

    events = events[events["roll"] == False]  # noqa: E712
    noise = np.random.default_rng(seed).normal(0.0, error_sd, (num_sim, len(events)))
    gap = events["surprise"].to_numpy() + noise
    clear = max(threshold * error_sd, MIN_GAP_MT)
    position = np.where(gap < -clear, 1.0, np.where(gap > clear, -1.0, 0.0))
    costs = CostModel().round_trip(events["entry_price"])
    pnl = position * events["gross_return"].to_numpy() - np.abs(position) * costs
    trades = np.abs(position).sum(axis=1)

    return pnl.sum(axis=1)[trades > 0] / trades[trades > 0]
