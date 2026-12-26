"""
Detection of cane harvest in Sentinel-1 backscatter time series.

Tall cane scatters strongly in cross-polarisation (VH). When a field is cut the volume scattering
disappears and VH drops by several dB between two passes, then recovers slowly as the ratoon grows.
"""

from typing import Tuple, Union

import numpy as np
import pandas as pd

from sugarlib.fortnights import fortnight_start


def to_db(power: np.ndarray) -> np.ndarray:

    """
    Converts linear backscatter to decibel. Non-positive values become NaN.
    """

    power = np.asarray(power, dtype=float)

    return 10.0 * np.log10(np.where(power > 0.0, power, np.nan))


def remove_scene_shocks(cane_db: np.ndarray, reference_db: np.ndarray) -> np.ndarray:

    """
    Removes the part of each pass that is common to the whole scene, such as wet soil after rain.

    Parameters
    ----------
    cane_db:
        Backscatter of the cane units, shape (passes, units).
    reference_db:
        Median backscatter of the surrounding non-cane land per pass, shape (passes,).

    Returns
    -------
    np.ndarray
        Backscatter net of the deviation of the reference from its own running median.
    """

    reference = pd.Series(reference_db)
    shock = (reference - reference.rolling(7, min_periods=1).median()).fillna(0.0).to_numpy()

    return cane_db - shock[:, None]


def detect_cuts(cane_db: np.ndarray, dates: pd.DatetimeIndex, drop_db: float = 2.5, lookback: int = 3,
                confirm_share: float = 0.5, cooldown_days: int = 210,
                relative_to_cane: bool = False) -> Tuple[np.ndarray, np.ndarray]:

    """
    Finds the pass at which each unit was first seen as cut.

    A unit is a candidate at pass t if VH lies more than ``drop_db`` below its median over the previous
    ``lookback`` passes. Drying soil and wilting leaves lower VH in all cane at once, whereas only a few
    percent of the fields are cut between two passes. The median drop of all cane in the chip is
    therefore subtracted when ``relative_to_cane`` is set. A candidate is confirmed if pass t+1 still
    shows at least ``confirm_share`` of the drop.
    On a given date everything is confirmed except the latest pass, for which only the candidates exist,
    so the two outputs together reproduce what was known on any date.

    Parameters
    ----------
    cane_db:
        Backscatter in dB, shape (passes, units).
    dates:
        Date of each pass.
    drop_db:
        Size of the drop that counts as a harvest.
    lookback:
        Number of previous passes in the reference level.
    confirm_share:
        Share of the drop that must remain at the next pass.
    cooldown_days:
        Minimum time between two harvests of the same unit.
    relative_to_cane:
        Measures each drop relative to the median drop of the cane units.

    Returns
    -------
    Tuple[np.ndarray, np.ndarray]
        Confirmed cuts and candidates, boolean arrays of shape (passes, units).
    """

    num_passes, num_units = cane_db.shape
    confirmed = np.zeros((num_passes, num_units), dtype=bool)
    candidates = np.zeros((num_passes, num_units), dtype=bool)
    last_cut = np.full(num_units, -np.inf)
    days = (pd.DatetimeIndex(dates) - pd.Timestamp("2014-01-01")).days.to_numpy()

    for t in range(lookback, num_passes):
        reference = np.median(cane_db[t - lookback:t], axis=0)
        drop = reference - cane_db[t:t + 2]
        if relative_to_cane:
            drop = drop - np.median(drop, axis=1, keepdims=True)
        candidates[t] = (drop[0] > drop_db) & (days[t] - last_cut > cooldown_days)
        if len(drop) == 2:
            confirmed[t] = candidates[t] & (drop[1] > confirm_share * drop_db)
            last_cut[confirmed[t]] = days[t]

    return confirmed, candidates


def fortnight_cut_share(confirmed_share: np.ndarray, candidate_share: np.ndarray, dates: pd.DatetimeIndex,
                        fortnight: pd.Timestamp, last_usable: pd.Timestamp) -> float:

    """
    Share of the units cut in a fortnight, as known when ``last_usable`` was the latest pass date.

    A cut seen at pass t happened somewhere between passes t-1 and t, so it is spread evenly over the
    days in between.

    Parameters
    ----------
    confirmed_share, candidate_share:
        Share of units confirmed or marked as candidate per pass.
    dates:
        Date of each pass.
    fortnight:
        Last day of the fortnight.
    last_usable:
        Passes after this date are ignored.

    Returns
    -------
    float
    """

    end = pd.Timestamp(fortnight)
    start = fortnight_start(end) - pd.Timedelta(days=1)
    last = dates.searchsorted(pd.Timestamp(last_usable), side="right") - 1
    share = 0.0
    for t in range(max(dates.searchsorted(start, side="right"), 1), last + 1):
        previous, current = dates[t - 1], dates[t]
        overlap = (min(current, end) - max(previous, start)).days
        if overlap <= 0:
            break
        cut = candidate_share[t] if t == last else confirmed_share[t]
        share += cut * overlap / (current - previous).days

    return float(share)


def observed_fraction(end: Union[str, pd.Timestamp], last_pass: pd.Timestamp) -> float:

    """
    Fraction of a fortnight already covered by radar when the last pass was flown on ``last_pass``.
    """

    end = pd.Timestamp(end)
    start = fortnight_start(end)
    length = (end - start).days + 1

    return float(np.clip(((pd.Timestamp(last_pass) - start).days + 1) / length, 0.0, 1.0))
