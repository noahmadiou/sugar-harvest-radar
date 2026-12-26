"""
Daily prices of the front ICE Sugar No. 11 contract.
"""

import pandas as pd
import requests

URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"


def download_prices(symbol: str = "SB=F", start: str = "2014-01-01", stop: str = "2026-12-25") -> pd.DataFrame:

    """
    Daily bars from Yahoo Finance, in cents per pound. Days without a close are dropped.
    """

    params = {"period1": int(pd.Timestamp(start).timestamp()), "period2": int(pd.Timestamp(stop).timestamp()),
              "interval": "1d"}
    response = requests.get(URL.format(symbol=symbol), params=params, headers={"User-Agent": "Mozilla/5.0"},
                            timeout=60)
    response.raise_for_status()
    result = response.json()["chart"]["result"][0]
    days = pd.to_datetime(result["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
    prices = pd.DataFrame(result["indicators"]["quote"][0], index=days.normalize().tz_localize(None))
    prices.index.name = "date"

    return prices[["open", "high", "low", "close", "volume"]].dropna(subset=["close"])


def roll_days(index: pd.DatetimeIndex) -> pd.Series:

    """
    Marks the days on which the continuous series may switch contracts.

    Sugar No. 11 contracts for March, May, July and October expire on the last business day of the month
    before delivery. The series is not back-adjusted, so the returns of the expiry day and of the day after
    can contain the spread between two contracts. Both are marked.
    """

    roll = pd.Series(False, index=index, name="roll")
    for month_end in index[index.month.isin([2, 4, 6, 9])].to_period("M").unique():
        last = index.searchsorted((month_end + 1).start_time) - 1
        roll.iloc[last:last + 2] = True

    return roll
