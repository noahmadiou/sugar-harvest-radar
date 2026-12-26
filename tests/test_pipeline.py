import numpy as np
import pandas as pd
import pytest

from sugarlib.backtest.engine import CostModel, event_window, run_backtest, trading_signal
from sugarlib.backtest.metrics import bootstrap_mean, deflated_sharpe_ratio, permutation_p_value, summarise_trades
from sugarlib.dataset import build_rain_table
from sugarlib.fortnights import fortnight_end, fortnight_ends, fortnight_start, harvest_season
from sugarlib.models.nowcast import walk_forward_nowcast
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
