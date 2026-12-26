# Trading sugar on Brazil's cane harvest, measured by radar

**Result: the idea did not make money.** From 2020 to 2026 the strategy made 34 trades and lost 21% after costs. None of the 19 variants tested was profitable.

The premise is sound: when the published cane crush beats expectations, sugar falls. The radar estimate is the weak link. It typically misses the published figure by 5.0 million tonnes (Mt), while the analysts it has to beat miss by 1.8 Mt (root mean squared errors).

![Cumulative return](figures/equity.png)

## The idea

1. Sentinel-1 radar sees through cloud and shows when a cane field has been cut.
2. Add up the cut area in Brazil's Centre-South and convert it into tonnes crushed.
3. Compare the estimate with the analyst consensus before UNICA, the industry body, publishes its fortnightly figure.
4. Go long ICE Sugar No. 11 if the estimate is clearly below consensus, short if it is clearly above. Exit after the report.

## What we found

| Question | Answer |
|---|---|
| Does radar see the harvest? | Yes, roughly. Its correlation with the official crush is 0.84 in the calibration years and 0.62 afterwards, but only 0.34 once the seasonal pattern is removed. |
| Does it improve a forecast without radar? | A little. The error falls from 5.7 to 5.4 Mt over 133 reports (p = 0.06). |
| Does it beat the analysts? | No. They were closer in 84% of 69 reports. |
| Does the price react to a surprise? | Yes. Each extra Mt lowers sugar by 0.30% on the day (t = -2.9, 74 reports). |
| Does the strategy make money? | No. The average trade lost 0.68% (95% interval -1.41% to +0.07%). |

### The price reacts to surprises

![Surprise and price](figures/event_study.png)

### The analysts are hard to beat

![Forecast errors](figures/rmse.png)

### The radar signal is noisy

![Radar and official crush](figures/radar_vs_crush.png)

Three causes stand out:

* **Sampling.** We read 189 squares of 10 km, not the whole region. That alone adds an error of about 2.7 Mt.
* **Satellite gap.** Sentinel-1B failed in December 2021. Half of the squares have no images from 2022 to 2024.
* **Moisture.** Rain and drying soil change the signal much like a harvest does. The correction removes only part of this.

## What it would take

If the estimate had independent errors, a trade would earn about 0.3% after costs with an error of 1 Mt and 0.2% with 2 Mt. By 5 Mt almost nothing is left. The radar would therefore need to be about as good as the analysts, and wrong at different times.

![Required accuracy](figures/required_accuracy.png)

The calendar has also changed. In 2026 the reports came late, and from May the Ministry of Agriculture published first, on irregular dates. A live version could no longer rely on a UNICA report every two weeks.

## Method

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

## Limits

* **Few trades.** 34 trades cannot prove that the signal is worthless, and they do not show that trading the opposite works.
* **Incomplete consensus.** Survey numbers were found for 77 of about 160 fortnights, some only through search summaries. Restricting the test to the best documented ones gives the same conclusion. See [data/README.md](data/README.md).
* **Settings.** The 0.5 threshold was not chosen on separate data. All thresholds tried are shown in notebook 4, and all lose.
* **Prices.** Daily closes of the front contract from Yahoo Finance, not intraday quotes.

This is a study, not investment advice.

## Repository

| Path | Content |
|---|---|
| [notebooks/1_radar_harvest_detection.ipynb](notebooks/1_radar_harvest_detection.ipynb) | From radar image to cut area |
| [notebooks/2_nowcasting_the_crush.ipynb](notebooks/2_nowcasting_the_crush.ipynb) | From cut area to tonnes, against the analysts |
| [notebooks/3_backtest.ipynb](notebooks/3_backtest.ipynb) | Event study, backtest and tests for luck |
| [notebooks/4_robustness_and_required_accuracy.ipynb](notebooks/4_robustness_and_required_accuracy.ipynb) | 19 variants, required accuracy, publication dates |
| `sugarlib/` | Detector, nowcast and backtest |
| `scripts/` | Data preparation, in order |
| `tests/` | Unit tests, including checks that no future data is used |

## Run it

```bash
pip install -r requirements.txt
pip install --no-deps git+https://github.com/staxmetrics/python_for_the_financial_economist
export PYTHONPATH=.
python scripts/4_download_prices.py     # needed for notebooks 3 and 4
python -m pytest
jupyter notebook
```

The course library is installed without its dependencies because it pins old versions.

Notebooks 2 to 4 run from the committed data. Notebook 1 plots one raw image series, so it also needs scripts 1 and 2. They download the cane maps (540 MB) and read the radar images over the network.
