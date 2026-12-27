"""
How many mills are running in a fortnight, as far as UNICA's earlier reports tell.

UNICA counts the mills at the end of each fortnight and often says how many will open or close in the
next one. The counts of a fortnight are published together with its crush, so a forecast only uses the
reports on earlier fortnights.
"""

import numpy as np
import pandas as pd

from sugarlib.fortnights import fortnight_end, fortnight_start

FULL_SEASON = 265.0                            # mills running in mid-season, only sets the scale
PRIOR_FOLLOW_THROUGH, PRIOR_MILLS = 0.85, 60   # announced openings and closures partly slip


def fortnight_of_year(end: pd.Timestamp) -> int:
    return (end.month - 1) * 2 + (end.day > 15)


def running_mills(known: pd.DataFrame) -> pd.Series:

    """
    Mills running at the end of each fortnight. Late in the season UNICA often reports closures only.
    These are subtracted from the largest count of that season.
    """

    largest = known.groupby(known.index.year)["operating"].transform("max")

    return known["operating"].fillna(largest - known["closed_so_far"]).dropna()


def follow_through(known: pd.DataFrame, running: pd.Series) -> tuple:

    """
    Share of the announced openings and closures that happened, pulled towards 85%.
    """

    following = pd.Series({e: running.get(fortnight_end(e + pd.Timedelta(days=1))) for e in running.index}, dtype=float)
    change = following - running
    shares = []
    for column, sign, months in (("expected_openings", 1, range(1, 6)), ("expected_closures", -1, range(1, 13))):
        announced = known[column].reindex(running.index)
        use = (announced > 0) & change.notna() & running.index.month.isin(months)
        shares.append((sign * change[use].sum() + PRIOR_FOLLOW_THROUGH * PRIOR_MILLS)
                      / (announced[use].sum() + PRIOR_MILLS))

    return tuple(shares)


def announced_end(report: pd.Series, start: float, opening_share: float, closing_share: float) -> float:

    """
    Mills running at the end of the fortnight according to the announcement in the last report.
    """

    if pd.notna(report["expected_operating"]):
        planned = report["expected_operating"]
        return start + opening_share * (planned - start) if np.isfinite(start) else planned
    if pd.notna(report["expected_openings"]) and report.name.month < 7:
        return start + opening_share * report["expected_openings"]
    if pd.notna(report["expected_closures"]):
        return start - closing_share * report["expected_closures"]

    return np.nan


def expected_mills(counts: pd.DataFrame, end: pd.Timestamp, decision: pd.Timestamp) -> tuple:

    """
    Mills running at the start and at the end of a fortnight, as expected on the decision date.

    The start is the last published count. If that report is missing, an older count is moved along the
    usual course of earlier seasons. The end is the average of the announced and the usual change.

    Parameters
    ----------
    counts:
        Content of ``mill_counts.csv`` with the column ``available``, the day each row became public.
    end:
        Last day of the fortnight.
    decision:
        Only rows public before this day are used.
    """

    known = counts[counts["available"] < decision]
    running = running_mills(known)
    earlier = running[running.index.year < end.year]
    usual = earlier.groupby([fortnight_of_year(e) for e in earlier.index]).mean()
    usual = usual.reindex(range(24)).interpolate(limit_area="inside")

    previous = fortnight_start(end) - pd.Timedelta(days=1)
    season = running[(running.index.year == end.year) & (running.index <= previous)]
    now, before = usual[fortnight_of_year(end)], usual[fortnight_of_year(previous)]
    start = before
    if previous in season.index:
        start = season[previous]
    elif len(season) and np.isfinite(before - usual[fortnight_of_year(season.index[-1])]):
        start = season.iloc[-1] + before - usual[fortnight_of_year(season.index[-1])]

    typical, announced = start + now - before, np.nan
    if previous in known.index:
        announced = announced_end(known.loc[previous], start, *follow_through(known, running))

    return start, typical if np.isnan(announced) else (announced + typical) / 2


def mill_activity(counts: pd.DataFrame, table: pd.DataFrame) -> pd.Series:

    """
    Expected average number of running mills per fortnight, relative to a full season.

    Early rows without an earlier season to compare with get the average of the same fortnight until 2016.
    They are only used to train the model.
    """

    levels = [np.mean(expected_mills(counts, end, decision)) for end, decision in table["decision_date"].items()]
    activity = pd.Series(levels, index=table.index, dtype=float) / FULL_SEASON
    first = activity[activity.index.year <= 2016]
    typical = first.groupby([first.index.month, first.index.day > 15]).transform("mean")

    return activity.fillna(typical).fillna(1.0)
