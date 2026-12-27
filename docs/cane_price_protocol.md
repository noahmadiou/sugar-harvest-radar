# Test protocol: cane price model

Written and committed before the model was scored on the test seasons. The commit history shows the order.

## Question

Can a model forecast the price Brazilian cane growers receive better than the official forecast, on seasons
it was not built on?

## Data split

| | Seasons | Use |
|---|---|---|
| Design | 2000/01 to 2014/15 | choosing the model |
| Test | 2015/16 to 2025/26 | one run of `scripts/11_test_cane_price.py` |
| Live | 2026/27 | still open, not scored |

The test numbers were downloaded together with the design numbers and passed through data checks, so they were
visible as raw figures. No model and no benchmark was scored on them.

## Model

Fixed in `sugarlib/models/cane_price.py`. For each of the next 1 to 12 months, a ridge regression explains the
change of the log cane price with the gap to New York sugar in reais, the gap to the cane price's own yearly
average, and the season. It is refitted at every date on prices published by then. About 90 variants and settings were compared
on the design seasons. The simplest good one was kept, because extra variables did not help reliably.

## Claims

1. **Main claim.** Parana, average price of the season. The model combined with the official forecast, at equal
   weights, beats the official forecast of the Consecana-Parana council. One forecast at the opening and one a month
   until the month before the season closes.
2. The model alone beats the official forecast on the same dates.
3. Sao Paulo, monthly price three months ahead. The model beats "no change", for prices from April 2015 on.

Loss is the squared log error. For claims 1 and 2 it is averaged within a season first, because all forecasts of a
season share one outcome. These two use an exact one-sided sign-flip test over the 11 seasons. Claim 3 uses
the Diebold-Mariano test with the Harvey-Leybourne-Newbold correction. The three p-values are corrected with Holm's
method. A claim passes below 5%.

## Also reported, whatever the result

- Average error (bias) of each forecast with a t-test over seasons.
- São Paulo results 1, 2 and 6 months ahead, and against a model without the sugar market.
- Coverage of 80% bands built from earlier errors with exponential decay probabilities (half-life 60 months).
- Results per season and per step of the season.
- Exploratory only: whether the model says anything about New York sugar itself.

## Design results, for comparison

Seasons 2004/05 to 2014/15, every forecast made with earlier data only. Typical error (root mean squared log
error): official 5.85%, model 4.85%, combined 5.04%. The combined forecast was better in 10 of 11 seasons.
São Paulo three months ahead: 43% lower squared error than "no change".

## Addendum: a second test on data never looked at

Written after the first test, which failed (see the README), and before this one was run.

The Consecana council of Alagoas and Sergipe publishes its own monthly cane price since September 1999. It was not
used anywhere before. The model stays exactly as frozen above.

- **Claim 4.** Alagoas and Sergipe, monthly price three months ahead, forecasts from January 2004 on. The model
  beats "no change" at 5% in the same Diebold-Mariano test.
- Also reported: 1, 2 and 6 months ahead, the results before and after April 2015, and Pernambuco (since 2015) and
  Paraíba (since 2018) after their first 36 months.

These states share the sugar market with the first two, so this is a check on new prices, not on new years.

## Results

Added after both tests. Each was run once, with the model as frozen above.

| Claim | Benchmark error | Model error | p-value | Corrected for all four |
|---|---|---|---|---|
| 1. Combined beats the official forecast, Paraná | 4.91% | 4.93% | 0.53 | 1.00 |
| 2. Model alone beats the official forecast, Paraná | 4.91% | 5.71% | 0.86 | 1.00 |
| 3. São Paulo, three months ahead | 9.78% | 8.77% | 0.16 | 0.48 |
| 4. Alagoas and Sergipe, three months ahead | 9.99% | 8.89% | 0.049 | 0.19 |

Claims 1 to 3 failed. Claim 4 passed the 5% mark set for it, but not once all four claims are counted together.

## Version 2: the next test

Version 2 raises the official Paraná forecast by its average miss in earlier seasons, faded by the share of cane
already sold, and combines it with the unchanged model at equal weights. It was picked from seven variants after the
first test, so its results up to 2025/26 are not evidence.

- `scripts/13_forecast_cane_price.py` logs each forecast before the season closes. The code stays unchanged.
- **Claim 5.** Version 2 beats the official forecast, by the loss and the sign-flip test of claim 1, on complete
  seasons from 2027/28 on. The season 2026/27 is reported but not counted, because it was half over when version 2
  was written.
- The first moment the test can reach 5% is after five seasons, and only if version 2 wins every one of them. A single
  good season proves nothing. It is scored once, after 2031/32.
