"""
Runs the addendum of docs/cane_price_protocol.md: the unchanged model on the cane prices of three other states.
"""

import numpy as np
import pandas as pd

from sugarlib.backtest.forecast_tests import diebold_mariano, log_error
from sugarlib.dataset import PROCESSED
from sugarlib.models.cane_price import monthly_forecasts


def report(table: pd.DataFrame, name: str) -> None:

    for horizon, group in table.groupby("horizon"):
        benchmark, model = (log_error(group.actual, group[c])**2 for c in ["no_change", "model"])
        statistic, p_value = diebold_mariano(benchmark, model, horizon)
        hit = (np.sign(group.model - group.no_change) == np.sign(group.actual - group.no_change)).mean()
        print(f"{name}, {horizon} months, n={len(group)}: no change {100 * np.sqrt(benchmark.mean()):.2f}%, model "
              f"{100 * np.sqrt(model.mean()):.2f}%, squared error {100 * (model.mean() / benchmark.mean() - 1):+.0f}%, "
              f"direction right {hit:.0%}, DM {statistic:.2f}, p {p_value:.4f}")


if __name__ == "__main__":
    prices = pd.read_csv(PROCESSED / "cane_price_northeast.csv", parse_dates=["month"])
    for state, group in prices.groupby("state"):
        group = group.set_index("month").sort_index().asfreq("MS")
        group["price"] = group.price.ffill()          # one missing month in Paraiba
        start = pd.Timestamp("2004-01-01") if state == "alagoas" else group.index[0] + pd.DateOffset(months=36)
        sugar = np.log(group.sugar_brl.ffill())
        table = monthly_forecasts(group.price, sugar, start=start).dropna()
        report(table, state)
        if state == "alagoas":
            split = pd.Timestamp("2015-04-01")
            report(table[(table.target < split) & (table.horizon == 3)], "alagoas until March 2015")
            report(table[(table.target >= split) & (table.horizon == 3)], "alagoas since April 2015")
