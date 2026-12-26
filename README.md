# Trading sugar on Brazil's cane harvest, measured by radar

**The idea did not make money.** From 2020 to 2026 it made 34 trades and lost 21% after costs. None of the 19 variants tested was profitable.

**Adding rain helped, but not enough.** It cut the forecast error by a third and the loss to 5%. The analysts are still more accurate. [See the second attempt](#second-attempt-add-rain).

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

![Typical error of each forecast](figures/accuracy_progress.png)

The model alone does not beat the analysts. Moving their number a little towards the model does, with 1.7 against 1.8 Mt, but there is about a 19% chance that this is luck.

![Published crush and the new estimate by season](figures/rain_nowcast.png)

Trading the new estimate with the same rule gives 36 trades, half of them winners, and a loss of 5% after costs. It is usually on the right side of the analysts, but the price reaction is too small and noisy to profit from it.

![Cumulative return of both models](figures/equity_rain.png)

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

</details>

## Limits

* **Few trades.** 34 trades cannot prove that the signal is worthless, and they do not show that trading the opposite works.
* **Incomplete consensus.** Survey numbers were found for 77 of about 160 fortnights, some only through search summaries. Restricting the test to the best documented ones gives the same conclusion. See [data/README.md](data/README.md).
* **Settings.** The 0.5 threshold was not chosen on separate data. All thresholds tried are shown in notebook 4, and all lose.
* **Used-up test data.** The rain model has now been judged on 2020 to 2026. Any further change needs new reports for a fair test.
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
| `sugarlib/` | Detector, nowcasts and backtest |
| `scripts/` | Data preparation, in order |
| `tests/` | Unit tests, including checks that no future data is used |

## Run it

```bash
pip install -r requirements.txt
pip install --no-deps git+https://github.com/staxmetrics/python_for_the_financial_economist
export PYTHONPATH=.
python scripts/4_download_prices.py     # needed for notebooks 3 to 5
python -m pytest
jupyter notebook
```

The course library is installed without its dependencies because it pins old versions.

Notebooks 2 to 5 run from the committed data and the prices. Notebook 1 plots one raw image series, so it also needs scripts 1 and 2. They download the cane maps (540 MB) and read the radar images over the network. Scripts 5 and 6 draw the animations. Script 7 rebuilds the rain series.
