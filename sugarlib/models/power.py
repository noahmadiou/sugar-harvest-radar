"""
How hard the cane mills are running, from their electricity.

Each meter is scaled between its own quiet and busy level, 0 is the off-season and 1 is full operation.
The levels come from the meter's previous year of readings. Every rule only looks backwards in time.
"""

import numpy as np
import pandas as pd

from sugarlib.fortnights import fortnight_start

LEVEL_DAYS, MAX_AGE_DAYS, GAP_DAYS = 365, 1100, 15   # readings that set the levels
MIN_READINGS, MIN_DISTINCT = 200, 40                 # fewer distinct values are contract figures, not readings
MIN_RANGE_MW, MIN_TOTAL_MW = 3.0, 150.0
STUCK_DAYS, SILENT_DAYS = 21, 30
STATE_DELAY = 10                                     # state totals follow the mills by about ten days
PUBLICATION_DAYS = 2                                 # only readings at least two days old are used


def remove_faults(power: pd.DataFrame) -> pd.DataFrame:

    """
    Blanks readings that are stuck at one value, and meters that are silent in mid-season.

    A mill does not stand still for a month between June and mid-September. A zero then means that the
    plant left the file, and it stays blank until it reports again.
    """

    history = power.rolling(730, min_periods=60)
    spread = history.quantile(0.9) - history.quantile(0.1)
    recent = power.rolling(STUCK_DAYS, min_periods=STUCK_DAYS)
    stuck = (recent.max() - recent.min() <= 0.01 * spread) & (power > 0.5)

    running = power.fillna(0) > 0
    month_day = power.index.month * 100 + power.index.day
    silent = (~running).rolling(SILENT_DAYS).sum() >= SILENT_DAYS
    silent = silent.mul((month_day >= 601) & (month_day <= 915), axis=0)
    state = pd.DataFrame(np.where(running, 0.0, np.where(silent, 1.0, np.nan)), power.index, power.columns)
    gone = state.ffill() == 1

    return power.mask(stuck | gone)


def meter_levels(readings: pd.Series, start: pd.Timestamp) -> tuple:

    """
    Quiet and busy level of a meter before ``start``, or None if it is no usable meter of a cane mill.
    """

    past = readings[:start - pd.Timedelta(days=GAP_DAYS + 1)].iloc[-LEVEL_DAYS:]
    past = past[past.index >= start - pd.Timedelta(days=MAX_AGE_DAYS)]
    if len(past) < MIN_READINGS or past.nunique() < MIN_DISTINCT:
        return None
    quiet, busy = past.quantile(0.1), past.quantile(0.8)

    return (quiet, busy) if busy > MIN_RANGE_MW and quiet < 0.6 * busy else None


def activity(meters: dict, end: pd.Timestamp, decision: pd.Timestamp, delay: int = 0) -> float:

    """
    Activity of a group of meters during a fortnight, weighted by their size.

    Parameters
    ----------
    meters:
        Valid readings per meter, from ``remove_faults``.
    end:
        Last day of the fortnight.
    decision:
        Only readings up to two days before this day are used.
    delay:
        Shifts the window, for meters that report late.

    Returns
    -------
    float
        NaN if less than half of the usual capacity reports.
    """

    shift = pd.Timedelta(days=delay)
    start, stop = fortnight_start(end) + shift, min(end + shift, decision - pd.Timedelta(days=PUBLICATION_DAYS))
    size = output = usual = 0.0
    for readings in meters.values():
        levels = meter_levels(readings, start)
        if levels is None:
            continue
        quiet, busy = levels
        usual += busy - quiet
        now = readings[start:stop]
        if len(now) >= 0.6 * ((stop - start).days + 1):
            size += busy - quiet
            output += now.mean() - quiet

    return output / size if size >= MIN_TOTAL_MW and size >= 0.5 * usual else np.nan


def power_activity(power: pd.DataFrame, decision_date: pd.Series) -> pd.DataFrame:

    """
    Activity per fortnight of the individually metered mills and of the state totals of small plants.
    """

    valid = remove_faults(power)
    readings = {plant: valid[plant].dropna() for plant in valid}
    totals = {k: v for k, v in readings.items() if k.startswith("PQU")}
    mills = {k: v for k, v in readings.items() if k not in totals}

    return pd.DataFrame([{"power_mills": activity(mills, end, decision),
                          "power_states": activity(totals, end, decision, STATE_DELAY)}
                         for end, decision in decision_date.items()], index=decision_date.index)
