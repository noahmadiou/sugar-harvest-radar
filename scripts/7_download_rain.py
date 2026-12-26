"""
Downloads daily rainfall over the cane belt and writes the regional series used by the nowcast.

Reads about 100 file sections over the network. Run after ``1_sample_chips.py``.
"""

from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import numpy as np
import pandas as pd

from sugarlib.dal.weather import cane_weights, daily_rain, list_files, read_file
from sugarlib.dataset import PROCESSED
from sugarlib.models.rain import lost_share

if __name__ == "__main__":
    with ProcessPoolExecutor(6, mp_context=get_context("spawn")) as pool:
        hourly = pd.concat(pool.map(read_file, list_files()))
    hourly = hourly[~hourly.index.duplicated(keep="last")].sort_index()
    rain = daily_rain(hourly)

    weights = cane_weights(pd.read_csv(PROCESSED / "cane_cells.csv"))
    table = pd.DataFrame({"rain_mm": np.nan_to_num(rain) @ weights,
                          "lost_share": lost_share(rain.to_numpy(), rain.index, weights)}, index=rain.index)
    table.rename_axis("date").round(5).to_csv(PROCESSED / "rain.csv")
