"""
Downloads the electricity of the cane mills since 2014. Later runs only refresh the last three months.
"""

from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from sugarlib.dal.power import daily_power, file_periods
from sugarlib.dataset import PROCESSED

PATH = PROCESSED / "mill_power.csv"

if __name__ == "__main__":
    today = pd.Timestamp.today().normalize()
    old = pd.read_csv(PATH, parse_dates=["day"], index_col="day") if PATH.exists() else pd.DataFrame()
    periods = file_periods(2014, today)[-3 if len(old) else 0:]
    with ThreadPoolExecutor(3) as pool:
        new = pd.concat(pool.map(daily_power, periods)).round(2)
    power = pd.concat([old[old.index < new.index.min()], new]) if len(old) else new
    power = power.loc[:, power.max() > 3].sort_index(axis=1).sort_index()
    power.to_csv(PATH, index_label="day")
    print(f"{power.shape[1]} plants and state totals until {power.index[-1].date()}")
