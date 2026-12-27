"""
Runs the test that docs/cane_price_protocol.md describes.
"""

import numpy as np
import pandas as pd
from scipy import stats

from sugarlib.backtest.forecast_tests import (diebold_mariano, error_band, holm, log_error, season_losses,
                                              sign_flip_p_value)
from sugarlib.dataset import PROCESSED
from sugarlib.models.cane_price import monthly_forecasts, season_forecasts

FORECASTS = ["official", "model", "combined"]
TEST_SEASONS, TEST_START = (2015, 2025), pd.Timestamp("2015-04-01")


def load_tables() -> tuple[pd.DataFrame, pd.DataFrame]:

    parana = pd.read_csv(PROCESSED / "cane_price_parana.csv", parse_dates=["month", "published"])
    sao_paulo = pd.read_csv(PROCESSED / "cane_price_sao_paulo.csv", parse_dates=["month"], index_col="month")

    return parana, sao_paulo


def percent(loss: pd.Series) -> pd.Series:

    return (100 * np.sqrt(loss)).round(2)


if __name__ == "__main__":
    parana, sao_paulo = load_tables()

    season = season_forecasts(parana, last=TEST_SEASONS[1])
    season = season[season.season >= TEST_SEASONS[0]]
    losses = season_losses(season, FORECASTS)
    print("PARANA, SEASON AVERAGE. Typical error in %")
    print(percent(losses.mean()).to_string())
    print("\nper season\n", percent(losses).to_string())
    steps = pd.DataFrame({c: (log_error(season.final, season[c])**2).groupby(season.step).mean() for c in FORECASTS})
    print("\nper step\n", percent(steps).T.to_string())
    for c in FORECASTS:
        mean = log_error(season.final, season[c]).groupby(season.season).mean()
        print(f"bias {c}: {100 * mean.mean():.2f}%, p-value {stats.ttest_1samp(mean, 0).pvalue:.2f}")
    p_values = {name: sign_flip_p_value(losses.official - losses[name]) for name in ["combined", "model"]}

    print("\nSAO PAULO, MONTHLY PRICE")
    sugar = np.log(sao_paulo.sugar_brl)
    monthly = monthly_forecasts(sao_paulo.price, sugar).dropna()
    monthly["history_only"] = monthly_forecasts(sao_paulo.price, sugar, market=False).dropna().model
    for horizon, group in monthly[monthly.target >= TEST_START].groupby("horizon"):
        loss = {c: log_error(group.actual, group[c])**2 for c in ["no_change", "model", "history_only"]}
        statistic, p_value = diebold_mariano(loss["no_change"], loss["model"], horizon)
        hit = (np.sign(group.model - group.no_change) == np.sign(group.actual - group.no_change)).mean()
        errors = [100 * np.sqrt(loss[c].mean()) for c in loss]
        print(f"{horizon} months, n={len(group)}: no change {errors[0]:.2f}%, model {errors[1]:.2f}%, history only "
              f"{errors[2]:.2f}%, squared error {100 * (loss['model'].mean() / loss['no_change'].mean() - 1):+.0f}%, "
              f"direction right {hit:.0%}, DM {statistic:.2f}, p {p_value:.4f}")
        if horizon == 3:
            p_values["sao_paulo_3_months"] = p_value

    three = monthly[monthly.horizon == 3].assign(error=lambda d: log_error(d.actual, d.model))
    band = pd.DataFrame([error_band(three, o) for o in three.origin[three.target >= TEST_START]])
    error = three.error[three.target >= TEST_START].values
    print(f"80% band three months ahead covered {((error >= band[0]) & (error <= band[1])).mean():.0%}")

    adjusted = holm(p_values)
    print("\nCLAIMS")
    for name, p_value in p_values.items():
        print(f"{name}: p {p_value:.4f}, corrected {adjusted[name]:.4f}, passes {adjusted[name] < 0.05}")
