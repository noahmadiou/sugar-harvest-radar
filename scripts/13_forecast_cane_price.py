"""
Forecasts the average cane price of the open season in Parana and logs it before the season closes.

    python scripts/13_forecast_cane_price.py --published 2026-11-26

``--published`` is the date of the newest resolution of the council. New months are added to the data first.
``--test`` changes no file.
"""

import argparse
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from sugarlib.dal.cane_price import PARANA_URL, download_open_season
from sugarlib.dal.prices import download_prices
from sugarlib.dataset import PROCESSED, ROOT
from sugarlib.models.cane_price import add_version_two, latest_average, season_forecasts, sugar_in_reais

TABLE, LOG = PROCESSED / "cane_price_parana.csv", ROOT / "data/live/cane_price_forecasts.csv"


def add_new_months(table: pd.DataFrame, new: pd.DataFrame, published: pd.Timestamp) -> pd.DataFrame:

    new = new[new.month > table.month.max()].copy()
    if new.empty:
        return table
    if len(new) > 1:
        raise SystemExit(f"{len(new)} new months. Add the older ones with their own publication dates first.")
    start, stop = published - pd.Timedelta(days=30), published + pd.Timedelta(days=1)
    sugar, rate = (download_prices(symbol, str(start.date()), str(stop.date())).close for symbol in ("SB=F", "BRL=X"))
    month = new.month.iloc[0]
    new = new.assign(season=month.year if month.month >= 4 else month.year - 1, published=published, date_known=True,
                     opening=False, source=PARANA_URL)
    new["sugar_brl"] = latest_average(sugar_in_reais(sugar, rate), new.published).round(5)

    return pd.concat([table, new[table.columns]], ignore_index=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--published", type=pd.Timestamp, default=pd.Timestamp.today().normalize())
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()

    table = pd.read_csv(TABLE, parse_dates=["month", "published"])
    table = add_new_months(table, download_open_season(), args.published)
    forecasts = add_version_two(season_forecasts(table), table)

    # 80% band from the misses of version two at the same point of all finished seasons
    row = forecasts.iloc[-1]
    past = forecasts[(forecasts.step == row.step) & forecasts.final.notna()]
    low, high = row.version_two * np.exp(np.log(past.final / past.version_two).quantile([0.1, 0.9]))
    entry = pd.DataFrame([{"logged_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
                           "season": f"{row.season}/{(row.season + 1) % 100}", "data_until": row.published.date(),
                           "official": row.official, "model": round(row.model, 4),
                           "combined": round(row.combined, 4), "version_two": round(row.version_two, 4),
                           "low_80": round(low, 4), "high_80": round(high, 4)}])
    print(entry.T.to_string(header=False))
    if not args.test:
        table.to_csv(TABLE, index=False)
        LOG.parent.mkdir(exist_ok=True)
        entry.to_csv(LOG, mode="a", header=not LOG.exists(), index=False)
