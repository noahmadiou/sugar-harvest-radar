# Trading sugar on Brazil's cane harvest, measured by radar

**The idea did not make money.** From 2020 to 2026 it made 34 trades and lost 21% after costs. None of the 19 variants tested was profitable.

**Rain and mill counts did what radar could not.** They cut the forecast error from 5.0 to 2.2 million tonnes (Mt). Combined with the analysts' number the model is more accurate than the analysts, 1.5 against 1.8 Mt. The trade turns from -21% to +5%, which is still within the range of luck. [See attempts two and three](#second-attempt-add-rain).

**A power meter on the mills is the newest idea.** Mills burn cane waste and sell the electricity, and the grid operator publishes it daily. It can replace the industry's own mill count when that comes late, but adds little on top of it. [See attempt four](#fourth-attempt-a-power-meter-on-the-mills).

**The price of cane itself is the latest target.** A model that beat the official forecast in 10 of 11 seasons was frozen and then tested on 11 new ones. The lead was gone. What did hold up is that the official forecast is about 2% too low on average. [See attempt five](#fifth-attempt-forecast-the-price-of-cane).

**The real test is 2027.** The model is frozen and will log each forecast before the report comes out.

![The four steps and how each turned out](figures/overview.png)

The price does react when the cane crush surprises the market. The radar estimate is just not accurate enough to see the surprise coming.

## 1. See the cut

Tall cane is bright in radar images. A cut field turns dark, and the detector marks it in orange. This is one 10 km square in São Paulo state over the 2019 season.

![Animation of fields being cut in one radar square](figures/field_film.gif)

The hard part is that the whole scene also changes, probably when the soil gets wet. The detector has to tell the two apart.

![Radar image before the harvest, after it, and when the whole scene brightens](figures/before_after.png)

## 2. Add it up

189 such squares, spread over the cane belt, give an estimate for the whole Centre-South. **2019 is the radar's best season.**

![Animation of the 2019 harvest spreading over the cane belt](figures/harvest_map.gif)

Other years are much noisier. From 2022 to 2024 half of the squares have no images, because the satellite Sentinel-1B failed.

![Radar estimate and official crush in every season](figures/radar_vs_crush.png)

## 3. Beat the analysts

This is where the idea breaks. The radar model typically misses the published crush by about 5 million tonnes (Mt), the analysts by 1.8 Mt. Radar improves a forecast made without it only slightly.

![Forecast errors of the models and the analysts](figures/rmse.png)

## 4. Trade the gap

The premise holds: each extra million tonnes lowers sugar by about 0.30% on the day of the report.

![Crush surprise against the sugar return](figures/event_study.png)

But trading on the radar's guess loses more often than it wins. The average trade lost 0.68% (95% interval -1.41% to +0.07%).

![Return of every trade](figures/trades.png)

## Second attempt: add rain

Mills stop when the fields are too wet for the harvesters. Daily rainfall over the cane belt explains most of the change from one fortnight to the next.

![Rain against crush, both as deviations from usual](figures/rain_vs_crush.png)

The new model was designed on data up to 2019 and then tested once on 2020 to 2026. Its typical error is 3.4 Mt instead of 5.0. **The gain comes from rain: without the radar the model is just as good.**

![Typical error of each forecast](figures/accuracy_rain.png)

The model alone does not beat the analysts. Moving their number a little towards the model does, with 1.7 against 1.8 Mt, but there is about a 19% chance that this is luck.

![Published crush and the new estimate by season](figures/rain_nowcast.png)

Trading the new estimate with the same rule gives 36 trades, half of them winners, and a loss of 5% after costs. It is usually on the right side of the analysts, but the price reaction is too small and noisy to profit from it.

![Cumulative return of both models](figures/equity_rain.png)

## Third attempt: count the running mills

Four fifths of the remaining error came from the start and the end of the season, when mills open and close. UNICA's reports count the running mills and often announce how many will start or stop next. 151 of these counts since 2014 were collected, each with its source.

![Mills running through each season since 2014](figures/mills_running.png)

The model uses only counts that were public before each forecast. Radar was dropped, because every version was more accurate without it on 2016 to 2019.

![Typical error of each forecast](figures/accuracy_progress.png)

The gain is largest where it was needed:

![Typical error by part of the season](figures/error_by_season_part.png)

There is about a 1 to 2% chance that the combined forecast is no better than the analysts. It was better in five of seven seasons and worse in 2023 and 2026.

**This is not a clean test.** The model was designed on 2016 to 2019, but the idea of counting mills came from looking at the errors of 2020 to 2026.

The better forecast made 31 trades, 19 of them winners, and 5% in total after costs. The average trade earned 0.19%, with a 95% interval from -0.63% to +1.00%.

![Cumulative return of the three models](figures/equity_mills.png)

## Fourth attempt: a power meter on the mills

Could a better mill count help further? Hardly. If the model knew the exact number of running mills, which nobody does at the time, the combined forecast would only improve from 1.48 to 1.45 Mt. What is missing is **how hard the mills run**.

Mills burn the crushed cane to make electricity. The grid operator ONS publishes the output of single power plants, about a day later. In 2016 to 2019, 11 to 16 metered mills were enough to follow the harvest of a region with about 270:

![Electricity of metered mills and the crush of the region](figures/mill_power.png)

The test on 2020 to 2026 gives a mixed answer:

![Typical error with and without electricity](figures/power_accuracy.png)

* **As a replacement it works.** Without any mill count, electricity lowers the model's error by a fifth, and the combined forecast still beats the analysts, 1.64 against 1.81 Mt.
* **On top of the counts it adds little.** The combined forecast stays at 1.5 Mt. The trade earns 3% instead of 5%, again within the range of luck.

**The first run failed.** In September 2025, 16 meters vanished from the file on one day, and the model read that as mills closing. With the first set of cleaning rules electricity made the forecast slightly worse, 1.51 against 1.48 Mt. The numbers above use stricter rules written after that.

![Metered mills that report output](figures/power_outage.png)

A second idea was dropped early: finding running mills by their heat in Landsat images. In a pilot with eight mills, sun-warmed fields and roofs drowned out the signal.

## Fifth attempt: forecast the price of cane

Growers are paid by the kilogram of sugar in their cane, at a price that councils of growers and mills set every month. It follows the sugar market with a delay of a month or two, so part of its next move should be known in advance.

![Cane price in São Paulo and New York sugar in reais](figures/cane_follows_sugar.png)

There is an official estimate to beat. Since 2000 the council of Paraná has published a dated forecast of the season's average price every month. The model was chosen on the seasons 2004 to 2014. Then the model, the claims and the pass mark were [written down and committed](docs/cane_price_protocol.md) before the seasons 2015 to 2025 were scored.

![Typical error of the official forecast, the model and both combined](figures/cane_price_test.png)

**The model failed the test.** On the design seasons, model and official forecast combined beat the official one in 10 of 11 seasons. On the new seasons they are level. Without the locked seasons this would have looked like a success.

The same model also forecasts monthly prices. Three months ahead in São Paulo it had 20% less squared error than "no change" on the new years and the right direction in 73% of the months, but this is not statistically certain (p = 0.16). A second test used three states not looked at before. It passed narrowly in Alagoas and Sergipe (p = 0.049), though nearly all of the gain there comes from before 2015.

![Gain over no change by state, before and after 2015](figures/cane_price_states.png)

**The most stable finding is a bias in the official forecast.** On average the season ended 2.3% above it (p = 0.006), by the same amount in both halves of the data.

![Average miss of the official forecast per season](figures/cane_price_official_bias.png)

Version 2 removes this bias and then adds the model. From 2004 to 2025 its typical error is 4.7% against 5.4% for the official forecast. **That is hindsight, not proof**, because it was one of seven variants compared after the test. Only new seasons can test it, which takes [at least five](docs/cane_price_protocol.md#version-2-the-next-test). Its forecasts are logged from now on:

| Season 2026/27, data until 29 October 2026 | R$ per kg of ATR |
|---|---|
| Official forecast | 0.916 |
| Version 2 | 0.935 (80% range 0.909 to 0.950) |

It is no signal for sugar futures. The market moves first and cane follows.

## The real test: 2027

From April 2027 each forecast is written down before the report:

```bash
# first add the latest crush and mill counts to data/processed
python scripts/7_download_rain.py
python scripts/9_download_power.py
python scripts/8_forecast_next.py 2027-04-15 --decision 2027-04-28 --consensus 17.5
```

The model, its settings and the trading rule stay as they are until the season is over. A second forecast that also uses electricity is logged next to it as a challenger, but does not set the position. The test is passed if the combined forecast has a smaller typical error than the consensus over the season.

The cane price is logged every month once the council of Paraná has published, and scored when the season closes at the end of March:

```bash
python scripts/13_forecast_cane_price.py --published 2026-11-26
```

## What it would take

The estimate would need to be about as accurate as the analysts, and wrong at different times. With independent errors of 2 Mt, a trade would earn roughly 0.2% after costs. By 5 Mt almost nothing is left.

![Return per trade by accuracy of the estimate](figures/required_accuracy.png)

The calendar has changed too. In 2026 the reports came late, and from May the Ministry of Agriculture published before UNICA, the industry body, on irregular dates.

![Days until publication by year](figures/publication_lag.png)

## Details

<details>
<summary><b>Method and course topics used</b></summary>

* **Point in time.** Every estimate uses only images and reports available on the trading day before publication.
* **Detector.** A field counts as cut if its signal falls 2 dB below the previous three passes and stays low. The setting was chosen on 2017 and 2018 only.
* **Nowcast.** A regression on the seasonal level, the last published deviation and the radar tonnes, re-estimated before each report.
* **Trade.** Enter at the close before the report and exit at the close of the report day. "Clearly" means half a forecast standard deviation. Costs are one tick and $2.50 per side. Windows with a contract roll are skipped.

The analysis builds on the library of the course [Python for the Financial Economist](https://github.com/staxmetrics/python_for_the_financial_economist):

| Course topic | Use here |
|---|---|
| Fully flexible probabilities | Weighting recent reports more in the nowcast |
| Entropy pooling | What if the radar had been as accurate as the analysts? |
| Risk metrics | Value at risk, expected shortfall, drawdown |
| Evaluation and attribution | Splitting the loss into right calls, wrong calls and costs |
| Estimation uncertainty | Bootstrap and permutation tests, deflated Sharpe ratio |
| Exponential decay probabilities | Error bands of the cane price forecasts |

</details>

## Limits

* **Few trades.** 34 trades cannot prove that the signal is worthless, and they do not show that trading the opposite works.
* **Incomplete consensus.** Survey numbers were found for 77 of about 160 fortnights, some only through search summaries. Restricting the test to the best documented ones gives the same conclusion. See [data/README.md](data/README.md).
* **Settings.** The 0.5 threshold was not chosen on separate data. All thresholds tried are shown in notebook 4, and all lose.
* **Used-up test data.** 2020 to 2026 has now been used four times. Only new reports can give a fair test.
* **Late mill counts.** In 2026 UNICA published its counts late, the one for the end of August on 23 October. Without them the model falls back on the usual course of the season, and 2026 was its worst year. Electricity is the backup, but its history has gaps too, and ONS may revise recent readings.
* **Cane price.** Eleven test seasons are few, so only a large gain could have been proven. The São Paulo council stopped publishing its monthly price freely after May 2026.
* **Prices.** Daily closes of the front contract from Yahoo Finance, not intraday quotes.

This is a study, not investment advice.

## Repository

| Path | Content |
|---|---|
| [notebooks/1_radar_harvest_detection.ipynb](notebooks/1_radar_harvest_detection.ipynb) | From radar image to cut area |
| [notebooks/2_nowcasting_the_crush.ipynb](notebooks/2_nowcasting_the_crush.ipynb) | From cut area to tonnes, against the analysts |
| [notebooks/3_backtest.ipynb](notebooks/3_backtest.ipynb) | Event study, backtest and tests for luck |
| [notebooks/4_robustness_and_required_accuracy.ipynb](notebooks/4_robustness_and_required_accuracy.ipynb) | 19 variants, required accuracy, publication dates |
| [notebooks/5_adding_rain.ipynb](notebooks/5_adding_rain.ipynb) | Second attempt: rain, the blend with the analysts, and the new backtest |
| [notebooks/6_counting_mills.ipynb](notebooks/6_counting_mills.ipynb) | Third attempt: running mills, checks for luck, and the new backtest |
| [notebooks/7_power_meter.ipynb](notebooks/7_power_meter.ipynb) | Fourth attempt: electricity of the mills, and what a perfect count would add |
| [notebooks/8_cane_price.ipynb](notebooks/8_cane_price.ipynb) | Fifth attempt: the price of cane, both tests, and version 2 |
| [docs/cane_price_protocol.md](docs/cane_price_protocol.md) | The rules of the cane price tests, written before they were run |
| `sugarlib/` | Detector, nowcasts and backtest |
| `scripts/` | Data preparation, in order |
| `tests/` | Unit tests, including checks that no future data is used |

## Run it

```bash
pip install -r requirements.txt
pip install --no-deps git+https://github.com/staxmetrics/python_for_the_financial_economist
export PYTHONPATH=.
python scripts/4_download_prices.py     # needed for notebooks 3 to 7
python -m pytest
jupyter notebook
```

The course library is installed without its dependencies because it pins old versions.

Notebooks 2 to 7 run from the committed data and the prices, notebook 8 from the committed data alone. Notebook 1 plots one raw image series, so it also needs scripts 1 and 2. They download the cane maps (540 MB) and read the radar images over the network. Scripts 5 and 6 draw the animations. Script 7 rebuilds the rain series, script 9 the electricity (about 600 MB of downloads, nothing is kept). Script 8 logs a live crush forecast, script 13 a cane price forecast. Scripts 11 and 12 repeat the two cane price tests.
