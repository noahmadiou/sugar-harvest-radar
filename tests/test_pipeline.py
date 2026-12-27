import numpy as np
import pandas as pd
import pytest

from sugarlib.backtest.engine import CostModel, event_window, run_backtest, trading_signal
from sugarlib.backtest.forecast_tests import diebold_mariano, error_band, holm, sign_flip_p_value
from sugarlib.backtest.metrics import bootstrap_mean, deflated_sharpe_ratio, permutation_p_value, summarise_trades
from sugarlib.dal.cane_price import parse_rows
from sugarlib.dataset import PROCESSED, build_rain_table, load_mill_counts
from sugarlib.fortnights import fortnight_end, fortnight_ends, fortnight_start, harvest_season
from sugarlib.models.cane_price import (add_version_two, latest_average, monthly_forecasts, past_miss,
                                        season_forecasts)
from sugarlib.models.mills import expected_mills, mill_activity, running_mills
from sugarlib.models.nowcast import walk_forward_nowcast
from sugarlib.models.power import activity, power_activity, remove_faults
from sugarlib.models.rain import blend_with_consensus, lost_share, rain_nowcast
from sugarlib.radar.harvest import detect_cuts, fortnight_cut_share, remove_scene_shocks


def simulated_fields(num_units=400, seed=1, noise=0.5):
    """Cane at -13 dB that falls by 5 dB at a random pass and recovers linearly over 200 days."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2020-01-05", "2020-12-20", freq="12D")
    cut = rng.integers(6, len(dates) - 2, num_units)
    db = np.full((len(dates), num_units), -13.0)
    for i, c in enumerate(cut):
        age = np.arange(len(dates) - c) * 12
        db[c:, i] -= np.clip(5.0 * (1 - age / 200), 0, None)
    return dates, db + rng.normal(0, noise, db.shape), cut


def test_fortnights():
    assert fortnight_end("2024-02-16") == pd.Timestamp("2024-02-29")
    assert fortnight_end("2024-02-15") == pd.Timestamp("2024-02-15")
    assert fortnight_start("2024-02-29") == pd.Timestamp("2024-02-16")
    assert len(fortnight_ends("2024-01-01", "2024-12-31")) == 24
    assert list(harvest_season(["2024-03-31", "2024-04-15"])) == [2023, 2024]


def test_detector_finds_the_cut():
    dates, db, cut = simulated_fields()
    cuts, _ = detect_cuts(db, dates)
    found = cuts.any(axis=0)
    assert found.mean() > 0.95
    assert np.mean(np.abs(cuts.argmax(axis=0)[found] - cut[found]) <= 1) > 0.95


def test_detector_has_few_false_alarms_on_uncut_cane():
    dates, _, _ = simulated_fields()
    noise = np.random.default_rng(3).normal(-13, 0.5, (len(dates), 2000))
    assert detect_cuts(noise, dates)[0].any(axis=0).mean() < 0.02


@pytest.mark.parametrize("last", [8, 15, 18, 25])
def test_detector_is_causal(last):
    """A run on the full history must reproduce what a run on truncated data would have said."""
    dates, db, _ = simulated_fields()
    confirmed, candidates = detect_cuts(db, dates)
    confirmed_then, candidates_then = detect_cuts(db[:last + 1], dates[:last + 1])
    assert np.array_equal(confirmed[:last], confirmed_then[:last])
    assert np.array_equal(candidates[last], candidates_then[last])
    for end in fortnight_ends("2020-03-01", "2020-11-30"):
        full = fortnight_cut_share(confirmed.mean(axis=1), candidates.mean(axis=1), dates, end, dates[last])
        then = fortnight_cut_share(confirmed_then.mean(axis=1), candidates_then.mean(axis=1), dates[:last + 1], end,
                                   dates[last])
        assert full == then


def test_scene_shock_is_removed():
    dates, db, _ = simulated_fields(noise=0.0)
    reference = np.full(len(dates), -12.0)
    reference[10] -= 4.0
    shocked = db.copy()
    shocked[10] -= 4.0
    assert np.allclose(remove_scene_shocks(shocked, reference), db)


def test_cut_shares_sum_to_detected_share():
    dates, db, _ = simulated_fields()
    cuts, candidates = detect_cuts(db, dates)
    ends = fortnight_ends("2020-01-01", "2021-01-15")
    total = sum(fortnight_cut_share(cuts.mean(axis=1), candidates.mean(axis=1), dates, e, dates[-1]) for e in ends)
    assert total == pytest.approx(cuts.mean(axis=1)[:-1].sum() + candidates[-1].mean())


def nowcast_panel(num=80, seed=5):
    rng = np.random.default_rng(seed)
    ends = fortnight_ends("2018-04-01", "2022-12-31")[:num]
    x = rng.uniform(0, 1, num)
    return pd.DataFrame({"radar": x, "crush": 10 + 30 * x + rng.normal(0, 1, num),
                         "decision_date": ends + pd.Timedelta(days=9),
                         "release_date": ends + pd.Timedelta(days=11)}, index=ends)


def test_nowcast_recovers_the_relation():
    panel = nowcast_panel()
    out = walk_forward_nowcast(panel, ["radar"])
    assert out["estimate"].notna().sum() == len(panel) - 24
    assert (out["estimate"] - panel["crush"]).std() < 1.5


def test_nowcast_ignores_the_future():
    panel = nowcast_panel()
    changed = panel.copy()
    changed.iloc[50:, changed.columns.get_loc("crush")] = 999.0
    a, b = (walk_forward_nowcast(p, ["radar"])["estimate"] for p in (panel, changed))
    assert np.allclose(a.iloc[24:51], b.iloc[24:51])


def test_signal_direction():
    s = trading_signal(pd.Series([40.0, 45.0, 50.0]), pd.Series([45.0] * 3), pd.Series([2.0] * 3), 1.0)
    assert list(s) == [1.0, 0.0, -1.0]


def price_frame():
    idx = pd.bdate_range("2024-01-01", periods=10)
    roll = [False] * 7 + [True] + [False] * 2
    return pd.DataFrame({"close": [20, 20, 21, 21, 20, 20, 20, 22, 22, 22.0], "roll": roll},
                        index=idx)


def test_event_window_and_weekend_release():
    prices = price_frame()
    assert event_window(prices, prices.index[2])["gross_return"] == pytest.approx(0.05)
    assert event_window(prices, "2024-01-06")["exit_date"] == pd.Timestamp("2024-01-08")


def test_backtest_costs_and_rolls():
    prices = price_frame()
    events = pd.DataFrame({"event_date": prices.index[[2, 4, 7]], "signal": [1.0, -1.0, 1.0]})
    trades = run_backtest(events, prices, CostModel(slippage_ticks=1.0, commission_usd=0.0))
    assert trades["net_return"].iloc[0] == pytest.approx(0.05 - 0.02 / 20)
    assert trades["net_return"].iloc[1] == pytest.approx(1 / 21 - 0.02 / 21)
    assert trades["position"].iloc[2] == 0.0 and trades["net_return"].iloc[2] == 0.0


def test_inference():
    rng = np.random.default_rng(0)
    returns = rng.normal(0, 0.02, 200)
    assert permutation_p_value(np.sign(returns), returns, 500) < 0.01
    assert permutation_p_value(rng.choice([-1, 1], 200), returns, 500) > 0.01
    low, high = bootstrap_mean(returns, 2000)
    assert low < returns.mean() < high
    good = rng.normal(0.004, 0.02, 200)
    assert deflated_sharpe_ratio(good, [0.2]) > deflated_sharpe_ratio(good, rng.normal(0, 0.1, 50))


def test_summary_counts():
    prices = price_frame()
    events = pd.DataFrame({"event_date": prices.index[[2, 4, 6, 8]], "signal": [1.0, -1.0, 1.0, 0.0]})
    summary = summarise_trades(run_backtest(events, prices), 16)
    assert summary["releases"] == 4 and summary["trades"] == 3


def test_wet_fields_dry_out():
    days = pd.date_range("2020-06-01", periods=6)
    lost = lost_share(np.array([[0.0], [20.0], [0.0], [0.0], [0.0], [0.0]]), days, np.ones(1))
    assert lost[0] == 0.0 and lost[1] == pytest.approx(0.8)
    assert (np.diff(lost[1:]) < 0).all()


def test_rain_nowcast_ignores_unpublished_figures():
    table = build_rain_table()
    base = rain_nowcast(table, first_year=2023)
    changed, day = table.copy(), pd.Timestamp("2024-07-31")
    changed.loc[changed["release_date"] >= table.loc[day, "decision_date"], "crush"] *= 3.0
    after = rain_nowcast(changed, first_year=2023)
    assert np.allclose(base.loc[:day, "estimate"].dropna(), after.loc[:day, "estimate"].dropna())
    assert not np.allclose(base["estimate"].dropna(), after["estimate"].dropna())

    first = blend_with_consensus(table.join(base[["estimate"]]))
    second = blend_with_consensus(changed.join(base[["estimate"]]))
    assert np.allclose(first.loc[:day].dropna(), second.loc[:day].dropna())


def test_rain_was_known_before_every_decision():
    table = build_rain_table()
    assert ((table["decision_date"] - table.index).dt.days >= 7).all()


def mill_table(values):
    index = pd.to_datetime([v[0] for v in values])
    columns = ["operating", "closed_so_far", "expected_openings", "expected_closures", "expected_operating"]
    counts = pd.DataFrame([v[1:] for v in values], index=index, columns=columns, dtype=float)
    counts["available"] = index + pd.Timedelta(days=12)
    return counts


def test_mill_counts_from_closures_and_announcements():
    nan = np.nan
    counts = mill_table([("2019-04-15", 100, nan, nan, nan, nan), ("2019-04-30", 200, nan, nan, nan, nan),
                         ("2020-04-15", 50, nan, 100, nan, nan), ("2020-09-30", 260, nan, nan, nan, nan),
                         ("2020-10-15", nan, 60, nan, nan, nan)])
    assert running_mills(counts)["2020-10-15"] == 200
    start, end = expected_mills(counts, pd.Timestamp("2020-04-30"), pd.Timestamp("2020-05-10"))
    assert start == 50 and end == pytest.approx((50 + 0.85 * 100 + 50 + 100) / 2)


def test_mill_model_ignores_later_reports():
    table = build_rain_table()
    counts, day = load_mill_counts(table["release_date"]), pd.Timestamp("2022-05-15")
    later = counts["available"] >= table.loc[day, "decision_date"]
    changed = counts.copy()
    changed.loc[later, ["operating", "closed_so_far", "expected_openings", "expected_closures"]] *= 0.3
    before, after = mill_activity(counts, table), mill_activity(changed, table)
    assert np.allclose(before[:day], after[:day]) and not np.allclose(before, after)


def test_forecast_of_unpublished_fortnight_matches_backtest():
    table, day = build_rain_table(), pd.Timestamp("2026-04-30")
    row = table.loc[day]
    live = build_rain_table(day, row["decision_date"], row["consensus"])
    assert np.isnan(live["crush"].iloc[-1])
    forecasts = [rain_nowcast(t, use_radar=False, use_mills=True, first_year=2024).loc[day] for t in (table, live)]
    assert forecasts[0]["estimate"] == pytest.approx(forecasts[1]["estimate"])


def seasonal_meter(days, busy):
    level = np.where((days.month >= 4) & (days.month <= 11), busy, 0.0)
    return pd.Series(level + np.random.default_rng(3).uniform(0, 1, len(days)).round(2), index=days)


def test_faulty_meters_are_blanked():
    days = pd.date_range("2018-01-01", "2020-12-31")
    power = pd.DataFrame({"stuck": seasonal_meter(days, 200), "gone": seasonal_meter(days, 200),
                          "closed": seasonal_meter(days, 200)})
    power.loc["2020-07-01":, "stuck"] = 200.0
    power.loc["2020-07-01":, "gone"] = 0.0
    power.loc["2020-11-01":, "closed"] = 0.0
    valid = remove_faults(power)
    assert valid.loc["2020-08-15":, ["stuck", "gone"]].isna().all().all()
    assert valid.loc["2020-07-05", "gone"] == 0.0            # not noticed yet, so no look-ahead
    assert (valid.loc["2020-11-05":, "closed"] == 0).all()   # a real end of the season


def test_activity_of_half_running_mills():
    days = pd.date_range("2018-01-01", "2020-12-31")
    meter = seasonal_meter(days, 200)
    meter["2020-07-01":"2020-07-15"] = 100.0
    value = activity({"a": meter}, pd.Timestamp("2020-07-15"), pd.Timestamp("2020-07-27"))
    assert value == pytest.approx(0.5, abs=0.01)
    contract = pd.Series(200.0, index=days)
    assert np.isnan(activity({"a": contract}, pd.Timestamp("2020-07-15"), pd.Timestamp("2020-07-27")))


def test_power_ignores_readings_after_the_decision():
    power = pd.read_csv(PROCESSED / "mill_power.csv", parse_dates=["day"], index_col="day").asfreq("D")
    dates = build_rain_table()["decision_date"]["2023-05-15":"2023-05-31"]
    changed = power.copy()
    changed.loc[dates.iloc[0] - pd.Timedelta(days=1):] *= 0.3
    before, after = power_activity(power, dates), power_activity(changed, dates)
    assert np.allclose(before.iloc[0], after.iloc[0]) and not np.allclose(before.iloc[1], after.iloc[1])


def test_missing_power_leaves_forecast_unchanged():
    table = build_rain_table()
    table["power_mills"], table["power_states"] = np.nan, np.nan
    kwargs = dict(use_radar=False, use_mills=True, first_year=2025)
    plain, power = rain_nowcast(table, **kwargs), rain_nowcast(table, use_power=True, **kwargs)
    assert np.allclose(plain["estimate"].dropna(), power["estimate"].dropna())


def cane_prices():
    return pd.read_csv(PROCESSED / "cane_price_parana.csv", parse_dates=["month", "published"])


def test_cane_price_forecast_ignores_the_future():
    """Scrambling everything published later must not move earlier forecasts."""
    table, day = cane_prices(), pd.Timestamp("2016-08-31")
    before = add_version_two(season_forecasts(table), table)
    later = table.published > day
    changed = table.copy()
    for column in ["price", "season_to_date", "official_forecast", "sugar_brl"]:
        changed.loc[later, column] *= np.random.default_rng(0).uniform(0.5, 2, later.sum())
    after = add_version_two(season_forecasts(changed), changed)
    old = before.published <= day
    columns = ["model", "combined", "corrected", "version_two"]
    assert old.sum() > 140
    np.testing.assert_allclose(before.loc[old, columns], after.loc[old, columns], rtol=1e-9)
    assert not np.allclose(before.loc[~old, "model"], after.loc[~old, "model"])


def test_monthly_cane_forecast_ignores_the_future():
    data = pd.read_csv(PROCESSED / "cane_price_sao_paulo.csv", parse_dates=["month"], index_col="month")
    full = monthly_forecasts(data.price, np.log(data.sugar_brl), start="2010-01-01")
    cut = data[:"2012-06-01"]
    short = monthly_forecasts(cut.price, np.log(cut.sugar_brl), start="2010-01-01")
    full = full[full.origin <= "2012-06-01"]
    np.testing.assert_allclose(full.model, short.model, rtol=1e-9)


def test_every_season_has_an_opening_forecast():
    """Twelve months ahead the seasonal terms are zero, which once dropped these forecasts silently."""
    forecasts = season_forecasts(cane_prices())
    assert forecasts[["model", "combined"]].notna().all().all()
    assert forecasts.groupby("season").opening.sum().eq(1).all()


def test_past_miss_uses_only_earlier_seasons():
    table = cane_prices()
    changed = table.copy()
    changed.loc[changed.season >= 2015, "season_to_date"] *= 2
    assert past_miss(table, 2015) == past_miss(changed, 2015)
    assert past_miss(table, 2016) < past_miss(changed, 2016)


def test_sugar_average_leaves_out_the_day_itself():
    series = pd.Series([1.0, 2.0, 3.0, 100.0], index=pd.date_range("2024-01-01", periods=4))
    assert latest_average(series, [pd.Timestamp("2024-01-04")], days=2)[0] == 2.5


def test_forecast_comparison_tests():
    assert sign_flip_p_value([1, 1, 1]) == 1 / 8
    assert holm({"a": 0.01, "b": 0.04, "c": 0.03}) == pytest.approx({"a": 0.03, "c": 0.06, "b": 0.06})
    rng = np.random.default_rng(0)
    base = pd.Series(rng.normal(size=200)**2)
    assert diebold_mariano(base + 1, base + rng.normal(0, 0.1, 200), 3)[1] < 0.001
    errors = pd.DataFrame({"target": pd.date_range("2000-01-01", periods=120, freq="MS"), "error": 0.0})
    errors.loc[119, "error"] = 9.0
    assert error_band(errors, pd.Timestamp("2009-11-01")) == (0.0, 0.0)


def test_reading_the_council_table():
    rows = parse_rows("Nov 1,0515 1,0985 1,1000 119,95\nDez/25 1,0 1,1 1,2 120,1\nJan 1,3 1,4 1,5 9,9\nFev\nFonte: x"
                      .replace("Nov 1", "Nov/25 1"))
    assert rows.month.tolist() == [pd.Timestamp(d) for d in ("2025-11-01", "2025-12-01", "2026-01-01")]
    assert rows.official_forecast.tolist() == [1.1, 1.2, 1.5]
