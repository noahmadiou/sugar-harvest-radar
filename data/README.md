# Data

`processed/` is committed. `raw/` is not: the scripts rebuild it.

| File | Content | Source |
|---|---|---|
| `cane_cells.csv` | Share of land under cane per 10 km cell, average of 2016-2019 | [Zheng et al. (2022)](https://doi.org/10.6084/m9.figshare.14213909) |
| `chips.csv` | The 200 sampled squares | `scripts/1_sample_chips.py` |
| `cut_share.csv` | Point-in-time cut share for every detector setting | `scripts/3_radar_cut_share.py` |
| `chip_cut_shares.npz` | The same per chip, for the chosen setting | `scripts/3_radar_cut_share.py` |
| `unica.csv` | Published crush per fortnight, with a link for each row | UNICA and Ministry of Agriculture figures, mostly as reported by [NovaCana](https://www.novacana.com) and [Forbes Brasil](https://forbes.com.br) |
| `crush_history.csv` | Crush per fortnight 2014 to 2016, with a link for each row | UNICA reports hosted by [NovaCana](https://www.novacana.com) |
| `rain.csv` | Daily rain over the cane belt and the share of harvest time lost to wet fields | ERA5 (Copernicus Climate Change Service), from the [Open-Meteo archive](https://github.com/open-meteo/open-data) |
| `mill_counts.csv` | Running mills per fortnight, closures so far and announced changes, with a link for each row | UNICA reports, directly or as quoted by [NovaCana](https://www.novacana.com) |
| `mill_power.csv` | Average output in MW per day of biomass plants in the Centre-South, and thermal totals per state (`PQU`) | [ONS open data](https://dados.ons.org.br), hourly generation per plant |
| `consensus.csv` | Analyst consensus per fortnight, with a link for each row | Mostly S&P Global (Platts) surveys, as reported by S&P, NovaCana, Forbes Brasil and other media |

The radar images are Copernicus Sentinel-1 data, processed by Catalyst and hosted on the [Microsoft Planetary Computer](https://planetarycomputer.microsoft.com/dataset/sentinel-1-rtc). Prices come from Yahoo Finance (`SB=F`) and are not redistributed here.

## unica.csv

* `crush_first` is the first published figure in million tonnes (Mt), `crush_final` the latest revision found in later reports. Revisions average 0.2 Mt.
* `release_date` is the day of publication, `event_date` the first trading day whose close can reflect it. UNICA publishes during the ICE session, so the two are equal. The ministry's 2026 figures were reported in the evening, so `event_date` is assumed to be the next business day.
* 2016 rows only provide last year's level.
* The first half of June 2026 is missing because no publication date was found.
* Late revisions for 2019 were not found, so `crush_final` is empty from the second half of May 2019.

## consensus.csv

The surveys have no free archive. The table was collected by hand and by search from news reports, so it is incomplete: 77 of about 160 fortnights, only one in 2019 and few in 2025. Coverage depends on what the media reported.

* `quality` is `high` if the number was read in the linked article or a second report, `medium` if it comes from a search engine's summary of the linked page, and `low` if it was derived, rests on one weak source, or its fortnight or timing is uncertain.
* `known_before_entry` is false if the survey appeared on the day of the report, which is too late to trade at the previous close.

## rain.csv and crush_history.csv

* ERA5 rainfall is a weather model's reconstruction, not gauge data. It is published about five days late, and every trade is decided at least seven days after the fortnight ends. The archive holds the final version, which can differ slightly from the first one.
* The 2014 to 2016 figures are revised ones, and their publication date is assumed to be 12 days after the fortnight. They only train the model.

## mill_counts.csv

* `operating` is the number of mills running at the end of the fortnight, including corn ethanol plants. Since late 2023 UNICA reports the mills that ran *during* a fortnight in October and November, so the closures of that fortnight are subtracted.
* `closed_so_far` counts the mills that have ended their season. `expected_openings`, `expected_closures` and `expected_operating` are UNICA's announcements for the next fortnight.
* `published` is the date of the source. `counted_later` marks five counts before 2020 that were only found in a report one year later and may be slightly revised.
* The table is incomplete, mostly in mid-season, when almost all mills run anyway.

## mill_power.csv

* Columns are licence numbers (CEG) of single plants, `CONJ.` for groups of plants, and `PQU` for the total of small thermal plants in a state. Plants that burn wood and one pulp mill are left out.
* The table is the raw reading. `sugarlib/models/power.py` removes contract values, stuck readings and plants that left the file.
* The state totals start in March 2021. Until April 2026 they move in weekly steps, so they look like running estimates of the operator rather than meter readings.
* 16 meters are missing from 16 September 2025 until late 2026, and the state totals stand still from March to early May 2026.
* ONS rewrites recent files. The values here are those of the download, not necessarily the first published ones.

## cane_price_*.csv and cane_products_parana.csv

Prices are in R$ per kilogram of recoverable sugar (ATR), as set by the Consecana councils and republished by [UDOP](https://www.udop.com.br/consecana).

* **Paraná.** `official_forecast` is the council's own forecast of the season's average price. Rows with `opening` are the forecasts before the first cane is sold. `published` is the date of the resolution. Where the document was missing (`date_known` is false) the 27th is assumed.
* The numbers come from UDOP's summary table and were checked against about 350 single resolutions. In 95% of the rows the forecast can be rebuilt from its own product prices and mix to within R$0.0005.
* Three errors in the summary table were corrected from the resolutions: the forecast of April 2023, the swapped price and average of September 2023, and the price of December 2025. Nineteen scanned resolutions were read with text recognition.
* `sugar_brl` is New York raw sugar in reais per kilogram of ATR, the average of the five trading days before publication, or the last five of the month for the other states. `sugar_cents` is the same in cents per pound. Prices are from Yahoo Finance, exchange rates from the Federal Reserve.
* **São Paulo** ends in May 2026, when the council closed its monthly price to non-subscribers. Growers and mills also agreed on new pricing rules there in April 2026, so later prices may not be comparable.
* **cane_price_northeast.csv** holds Alagoas and Sergipe, Pernambuco and Paraíba, before deductions where the table shows both. March 2019 is missing in Paraíba. The last four months of 2016 lack their year in the Pernambuco table and were placed by their position.
* **cane_products_parana.csv** holds what mills were paid for export sugar and hydrous ethanol. It is only used for a look back at the test.
