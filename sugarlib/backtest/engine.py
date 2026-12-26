"""
Event-driven backtest around UNICA releases.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class CostModel:

    """
    Cost of trading one ICE Sugar No. 11 contract (112,000 lb, tick 0.01 c/lb = USD 11.20).
    """

    slippage_ticks: float = 1.0
    commission_usd: float = 2.5
    tick: float = 0.01
    pounds: float = 112_000.0

    def round_trip(self, price: np.ndarray) -> np.ndarray:

        """
        Round-trip cost as a fraction of notional at a price in cents per pound.
        """

        commission_cents = self.commission_usd * 100.0 / self.pounds

        return 2.0 * (self.slippage_ticks * self.tick + commission_cents) / np.asarray(price)


def trading_signal(estimate: pd.Series, consensus: pd.Series, sigma: pd.Series, threshold: float) -> pd.Series:

    """
    Long when the crush estimate is clearly below consensus, short when clearly above.

    Parameters
    ----------
    estimate:
        Crush estimate.
    consensus:
        Mean analyst estimate.
    sigma:
        Standard deviation of the estimate's past out-of-sample errors.
    threshold:
        Number of standard deviations that counts as clear.

    Returns
    -------
    pd.Series
        1, 0 or -1.
    """

    z = (estimate - consensus) / sigma

    return pd.Series(np.where(z < -threshold, 1.0, np.where(z > threshold, -1.0, 0.0)), index=z.index)


def event_window(prices: pd.DataFrame, event_date, entry_lag: int = 1, exit_lag: int = 0) -> dict:

    """
    Prices around one release, using closes only.

    Parameters
    ----------
    prices:
        Daily prices with the column ``close`` and, optionally, the boolean ``roll`` that marks the
        first day of a new front contract.
    event_date:
        First trading day on which the figure is public. A non-trading day is moved to the next trading day.
    entry_lag:
        Trading days before the release at which the position is opened.
    exit_lag:
        Trading days after the release at which it is closed.

    Returns
    -------
    dict
        Entry and exit date, entry price, return, and whether a contract roll falls inside the window.
    """

    pos = prices.index.searchsorted(pd.Timestamp(event_date))
    first, last = pos - entry_lag, pos + exit_lag
    if first < 0 or last >= len(prices):
        return {}

    close = prices["close"].to_numpy()
    roll = bool(prices["roll"].iloc[first + 1:last + 1].any()) if "roll" in prices else False

    return {"entry_date": prices.index[first], "exit_date": prices.index[last], "entry_price": close[first],
            "gross_return": close[last] / close[first] - 1.0, "roll": roll}


def run_backtest(events: pd.DataFrame, prices: pd.DataFrame, costs: CostModel = CostModel(),
                 entry_lag: int = 1, exit_lag: int = 0) -> pd.DataFrame:

    """
    Turns signals into trades with unlevered returns net of costs.

    Parameters
    ----------
    events:
        One row per release with the columns ``event_date`` and ``signal``.
    prices:
        Daily prices, see ``event_window``.
    costs:
        Cost model.
    entry_lag, exit_lag:
        Holding window in trading days around the release.

    Returns
    -------
    pd.DataFrame
        The events with prices, returns and costs. Windows that contain a contract roll are not traded.
    """

    windows = pd.DataFrame([event_window(prices, d, entry_lag, exit_lag) for d in events["event_date"]],
                           index=events.index)
    trades = events.join(windows)
    trades["position"] = trades["signal"].where(trades["roll"] == False, 0.0).fillna(0.0)  # noqa: E712
    trades["cost"] = trades["position"].abs() * costs.round_trip(trades["entry_price"])
    trades["net_return"] = (trades["position"] * trades["gross_return"]).fillna(0.0) - trades["cost"].fillna(0.0)

    return trades
