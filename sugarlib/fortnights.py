"""
UNICA reports by half-month: the 1st to the 15th (H1) and the 16th to month end (H2).

Every fortnight is identified by its last calendar day.
"""

import numpy as np
import pandas as pd


def fortnight_end(date) -> pd.Timestamp:

    """
    Last day of the fortnight that contains a date.

    Parameters
    ----------
    date:
        Any date-like value.

    Returns
    -------
    pd.Timestamp
        The 15th or the last day of the month.
    """

    date = pd.Timestamp(date).normalize()

    return date.replace(day=15) if date.day <= 15 else date + pd.offsets.MonthEnd(0)


def fortnight_start(end) -> pd.Timestamp:

    """
    First day of the fortnight that ends on a given day.
    """

    end = pd.Timestamp(end)

    return end.replace(day=1) if end.day == 15 else end.replace(day=16)


def fortnight_ends(start, stop) -> pd.DatetimeIndex:

    """
    All fortnight ends in a closed date interval.
    """

    days = pd.date_range(start, stop, freq="D")

    return days[(days.day == 15) | days.is_month_end]


def fortnight_of_year(ends) -> np.ndarray:

    """
    Position of each fortnight within the calendar year, 0 to 23.
    """

    ends = pd.DatetimeIndex(ends)

    return ((ends.month - 1) * 2 + (ends.day > 15).astype(int)).to_numpy()


def harvest_season(ends) -> np.ndarray:

    """
    Starting year of the Centre-South season (April to March) of each fortnight.
    """

    ends = pd.DatetimeIndex(ends)

    return np.where(ends.month >= 4, ends.year, ends.year - 1)
