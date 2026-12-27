"""
Assembles the point-in-time panel: one row per fortnight of the April to November harvest.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from sugarlib.fortnights import fortnight_start
from sugarlib.models.mills import mill_activity
from sugarlib.models.power import power_activity

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data/processed"
CANE_MHA = 9.05          # mapped cane area in the Centre-South
TONNES_PER_HA = 75.0     # typical yield, only sets the scale because the nowcast re-estimates the slope


def load_cut_share(drop_db: float = 2.0, correction: str = "land") -> pd.DataFrame:

    """
    Point-in-time cut share for one detector setting.
    """

    table = pd.read_csv(PROCESSED / "cut_share.csv", parse_dates=["fortnight_end"])

    return table[(table["drop_db"] == drop_db) & (table["correction"] == correction)].set_index("fortnight_end")


def load_prices() -> pd.DataFrame:

    """
    Daily prices written by ``scripts/4_download_prices.py``.
    """

    return pd.read_csv(ROOT / "data/raw/prices.csv", parse_dates=["date"], index_col="date")


def seasonal_norm(crush: pd.Series, years: int = 3) -> pd.Series:

    """
    Average crush in the same fortnight of the previous seasons.
    """

    norm = {}
    for end in crush.index:
        same = [end - pd.DateOffset(years=k) for k in range(1, years + 1)]
        norm[end] = crush.reindex(same).mean()

    return pd.Series(norm)


def last_published_anomaly(anomaly: pd.Series, release_date: pd.Series, decision_date: pd.Series) -> pd.Series:

    """
    Deviation from the seasonal norm in the latest fortnight that was public on the decision date.

    Zero at the start of a season, when nothing has been published yet.
    """

    out = pd.Series(0.0, index=anomaly.index)
    for end, decision in decision_date.items():
        public = anomaly[(release_date < decision) & (anomaly.index < end)
                         & (anomaly.index > end - pd.Timedelta(days=50))].dropna()
        if len(public):
            out[end] = public.iloc[-1]

    return out


def build_panel(drop_db: float = 2.0, correction: str = "land") -> pd.DataFrame:

    """
    Joins official crush, consensus and radar.

    Returns
    -------
    pd.DataFrame
        ``crush`` is the first published figure. ``seasonal`` and ``last_anomaly`` are what is known
        without radar, ``radar`` is the cut area in Mt. ``decision_date`` is the trading day before the
        figure becomes public.
    """

    dates = ["fortnight_end", "release_date", "event_date"]
    unica = pd.read_csv(PROCESSED / "unica.csv", parse_dates=dates, index_col="fortnight_end")
    consensus = pd.read_csv(PROCESSED / "consensus.csv", parse_dates=["fortnight_end"], index_col="fortnight_end")

    level = unica["crush_final"].fillna(unica["crush_first"])
    panel = unica[["publisher", "release_date", "event_date"]].copy()
    panel["crush"] = unica["crush_first"]
    panel["seasonal"] = seasonal_norm(level)
    panel["decision_date"] = panel["event_date"] - pd.offsets.BDay(1)
    panel = panel.dropna(subset=["event_date"])

    panel["last_anomaly"] = last_published_anomaly(panel["crush"] - panel["seasonal"], panel["release_date"],
                                                   panel["decision_date"])
    cut = load_cut_share(drop_db, correction)
    panel["cut_share"], panel["chips"] = cut["cut_share"], cut["chips"]
    panel["radar"] = panel["cut_share"] * CANE_MHA * TONNES_PER_HA
    panel["radar_se"] = cut["cut_share_se"] * CANE_MHA * TONNES_PER_HA
    panel["consensus"], panel["quality"] = consensus["consensus"], consensus["quality"]
    panel["surprise"] = panel["crush"] - panel["consensus"]
    panel["tradable"] = consensus["known_before_entry"].reindex(panel.index).eq(True) & panel["consensus"].notna()

    return panel


def load_mill_counts(release_date: pd.Series) -> pd.DataFrame:

    """
    Mill counts per fortnight with the day each row became public.

    Five counts before 2020 were only found in a report one year later. The original report had them too,
    so they are dated with the release of their own fortnight.
    """

    counts = pd.read_csv(PROCESSED / "mill_counts.csv", parse_dates=["fortnight_end", "published"],
                         index_col="fortnight_end")
    own_release = release_date.reindex(counts.index).fillna(counts["published"])
    counts["available"] = counts["published"].where(~counts["counted_later"], own_release)

    return counts


def add_power(table: pd.DataFrame) -> pd.DataFrame:

    """
    Adds the electricity of the cane mills to the result of ``build_rain_table``. Takes some seconds.
    """

    power = pd.read_csv(PROCESSED / "mill_power.csv", parse_dates=["day"], index_col="day").asfreq("D")

    return table.join(power_activity(power, table["decision_date"]))


def build_rain_table(next_fortnight: pd.Timestamp = None, decision: pd.Timestamp = None,
                     consensus: float = np.nan) -> pd.DataFrame:

    """
    Input of ``rain_nowcast``: one row per fortnight with a published figure since 2014.

    ``next_fortnight``, ``decision`` and ``consensus`` add a row for a figure that is not published yet.

    ERA5 is published with a delay of five days. Every decision date is at least seven days after the end
    of the fortnight, so the rain was known.
    """

    dates = ["fortnight_end", "release_date", "event_date"]
    history = pd.read_csv(PROCESSED / "crush_history.csv", parse_dates=["fortnight_end"], index_col="fortnight_end")
    unica = pd.read_csv(PROCESSED / "unica.csv", parse_dates=dates, index_col="fortnight_end").loc["2017-04-01":]
    rain = pd.read_csv(PROCESSED / "rain.csv", parse_dates=["date"], index_col="date")

    table = pd.concat([history[["crush"]], unica["crush_first"].dropna().to_frame("crush")])
    table = table[table.index.month.isin(range(4, 12))]
    assumed = pd.Series(table.index + pd.Timedelta(days=12), index=table.index)     # only before 2017
    table["release_date"] = unica["release_date"].reindex(table.index).fillna(assumed)
    event = unica["event_date"].reindex(table.index).fillna(table["release_date"])
    table["decision_date"] = event - pd.offsets.BDay(1)
    if next_fortnight is not None:
        table = table[table.index < next_fortnight]
        table.loc[next_fortnight, "decision_date"] = decision
    table["lost"] = [rain.loc[fortnight_start(e):e, "lost_share"].mean() for e in table.index]
    panel = build_panel()
    for column in ("cut_share", "consensus", "quality", "tradable"):
        table[column] = panel[column].reindex(table.index)
    if next_fortnight is not None:
        table.loc[next_fortnight, "consensus"] = consensus
    table["mills"] = mill_activity(load_mill_counts(table["release_date"]), table)

    return table


def root_mean_square(x) -> float:
    return float(np.sqrt(np.nanmean(np.asarray(x, dtype=float) ** 2)))
