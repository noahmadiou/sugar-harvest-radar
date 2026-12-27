"""
Forecasts the price that cane growers receive, in R$ per kilogram of recoverable sugar (ATR).

Mills are paid on contracts signed months earlier, so the cane price follows the sugar market with a delay.
The model measures how far the cane price stands from New York sugar in reais and from its own yearly
average, and learns from past months how much of these gaps closes within one to twelve months.

Every fit uses only prices that were published on the day of the forecast.
"""

import numpy as np
import pandas as pd

RIDGE = 5.0
KG_ATR_FACTOR = 0.5803            # R$/kg of raw sugar to R$/kg of ATR, from the Consecana circular of April 2012
FIRST_SEASON = 2004               # the earlier seasons are only used for training

# Share of a season's sales that is known after each forecast, median of the seasons 2000-2014.
SOLD = [0, 0.072, 0.17, 0.27, 0.375, 0.47, 0.577, 0.67, 0.766, 0.853, 0.916, 0.952, 1.0]


def sugar_in_reais(sugar: pd.Series, usdbrl: pd.Series) -> pd.Series:

    """
    Daily New York raw sugar (cents per pound) as the price of one kilogram of ATR in reais.
    """

    rate = usdbrl.dropna().reindex(sugar.index, method="ffill", limit=7)

    return (sugar / 100 * 2.20462 * rate * KG_ATR_FACTOR).dropna()


def latest_average(series: pd.Series, dates: pd.Series, days: int = 5) -> np.ndarray:

    """
    Average of the last trading days before each date. The day itself is not used.
    """

    return np.array([series[series.index < date].iloc[-days:].mean() for date in dates])


def state(history: pd.Series, sugar: float) -> np.ndarray:

    """
    What the model sees: a constant, the gap to the sugar market and the gap to the yearly average.
    The level is the average of the last three published months. Everything is in logs.
    """

    level = history.iloc[-3:].mean()

    return np.array([1.0, sugar - level, history.iloc[-12:].mean() - level, level])


def _season_shift(origin: np.ndarray, horizon: int) -> np.ndarray:

    angle = 2 * np.pi * (origin % 12 + 1) / 12
    ahead = angle + 2 * np.pi * horizon / 12

    return np.c_[np.sin(ahead) - np.sin(angle), np.cos(ahead) - np.cos(angle)]


def forecast_month(origins: np.ndarray, states: np.ndarray, prices: dict, now: int, current: np.ndarray,
                   horizon: int, ridge: float = RIDGE) -> float:

    """
    Log price `horizon` months ahead. Months are counted from 1970. Only origins whose outcome is already
    published enter the regression, which is a ridge on scaled regressors.
    """

    known = np.array([m + horizon <= now and m + horizon in prices for m in origins])
    x = np.c_[states[known, :3], _season_shift(origins[known], horizon)]
    y = np.array([prices[m + horizon] for m in origins[known]]) - states[known, 3]

    scale = np.sqrt((x**2).mean(0))
    scale[scale < 1e-9] = 1.0     # twelve months ahead the season does not change
    z = x / scale
    beta = np.linalg.solve(z.T @ z + ridge * np.eye(z.shape[1]), z.T @ y) / scale
    row = np.r_[current[:3], _season_shift(np.array([now]), horizon)[0]]

    return current[3] + row @ beta


def month_number(dates) -> np.ndarray:

    return np.asarray(pd.DatetimeIndex(dates).values.astype("datetime64[M]").astype(int))


def season_forecasts(table: pd.DataFrame, first: int = FIRST_SEASON, last: int = None) -> pd.DataFrame:

    """
    Forecasts the average price of the season at every publication of the Parana council.

    Sold cane enters at its known average price, the rest at the forecast of each coming month. `combined`
    gives the model and the official forecast the same weight.
    """

    table = table.sort_values(["published", "month"], kind="stable")
    monthly = table[~table.opening].drop_duplicates("month", keep="last")
    log_price = np.log(monthly.set_index("month").price)
    months, prices = month_number(log_price.index), dict(zip(month_number(log_price.index), log_price.values))

    # states need half a year of prices
    origins = months[5:]
    sugar = np.log(monthly.sugar_brl.values)
    states = np.array([state(log_price.iloc[:i + 1], sugar[i]) for i in range(5, len(months))])

    rows = []
    for row in table[table.season >= first].itertuples():
        if last is not None and row.season > last:
            continue
        start = pd.Timestamp(row.season, 5 if row.season <= 2007 else 4, 1)
        calendar = month_number(pd.date_range(start, periods=11 if row.season == 2007 else 12, freq="MS"))
        now = month_number([row.month])[0]
        shares = np.diff(SOLD)[:len(calendar)]
        ahead = (calendar > now) | row.opening
        if not ahead.any():
            continue
        current = state(log_price[log_price.index <= row.month], np.log(row.sugar_brl))
        future = [np.exp(forecast_month(origins, states, prices, now, current, max(month - now, 1)))
                  for month in calendar[ahead]]
        rest = shares[ahead].sum()
        sold = 0.0 if row.opening else 1 - rest
        model = (sold * (row.season_to_date if sold else 0.0) + shares[ahead] @ future) / (sold + rest)
        rows.append({"season": row.season, "month": row.month, "published": row.published, "opening": row.opening,
                     "official": row.official_forecast, "model": model, "sold": sold})

    result = pd.DataFrame(rows)
    result["combined"] = np.sqrt(result.model * result.official)
    result["step"] = result.groupby("season").cumcount()
    finals = table[~table.opening].groupby("season").agg(final=("season_to_date", "last"), last_month=("month", "last"))
    finals.loc[finals.last_month.dt.month.isin(range(5, 13)), "final"] = np.nan     # season still open

    return result.join(finals.final, on="season")


def past_miss(table: pd.DataFrame, season: int, prior: float = 3.0) -> float:

    """
    Average miss of the official forecast in all earlier seasons, for a season with no cane sold yet.

    The miss fades with the share already sold. Every season counts once, and `prior` extra seasons
    without any miss pull the estimate towards zero.
    """

    past = table[table.season < season].sort_values(["season", "month"], kind="stable")
    final = past[~past.opening].groupby("season").season_to_date.last()
    past = past.assign(step=past.groupby("season").cumcount(), count=past.groupby("season").month.transform("size"))
    past = past[past.step < past["count"] - 1]
    left = 1 - np.array(SOLD)[past.step]
    miss = np.log(past.season.map(final) / past.official_forecast)
    slopes = pd.DataFrame({"xy": miss * left, "xx": left**2}).groupby(past.season).mean()

    return slopes.xy.sum() / (slopes.xx.sum() * (1 + prior / len(slopes)))


def add_version_two(forecasts: pd.DataFrame, table: pd.DataFrame) -> pd.DataFrame:

    """
    Version two: the official forecast without its average past miss, combined with the model at equal weights.
    It was designed after the test of version one, so only prices published after December 2026 can test it.
    """

    miss = forecasts.season.map({s: past_miss(table, s) for s in forecasts.season.unique()})
    corrected = forecasts.official * np.exp(miss * (1 - np.array(SOLD)[forecasts.step]))

    return forecasts.assign(corrected=corrected, version_two=np.sqrt(corrected * forecasts.model))


def monthly_forecasts(price: pd.Series, sugar: pd.Series, horizons=(1, 2, 3, 6), start: str = "2004-01-01",
                      market: bool = True) -> pd.DataFrame:

    """
    Forecasts a monthly cane price some months ahead, from the end of every month since `start`.

    `sugar` is the log sugar price in reais at each month-end. `no_change` repeats the last price. With
    `market=False` the model only sees the price's own history, which shows what the sugar market adds.
    """

    log_price = np.log(price)
    months, prices = month_number(price.index), dict(zip(month_number(price.index), log_price.values))
    states = np.array([state(log_price.iloc[:i + 1], sugar.loc[price.index[i]] if price.index[i] in sugar.index
                             else np.nan) for i in range(len(price))])
    if not market:
        states[:, 1] = 0.0
    usable = np.isfinite(states).all(1) & (np.arange(len(price)) >= 11)
    origins, seen = months[usable], states[usable]

    rows = []
    for i in np.flatnonzero(usable & (price.index >= start)):
        for horizon in horizons:
            target = price.index[i] + pd.DateOffset(months=horizon)
            model = np.exp(forecast_month(origins, seen, prices, months[i], states[i], horizon))
            rows.append((price.index[i], target, horizon, model, price.iloc[i], price.get(target, np.nan)))

    return pd.DataFrame(rows, columns=["origin", "target", "horizon", "model", "no_change", "actual"])
