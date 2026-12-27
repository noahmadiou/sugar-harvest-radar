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
