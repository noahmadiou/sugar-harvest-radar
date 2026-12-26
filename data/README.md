# Data

`processed/` is committed. `raw/` is not: the scripts rebuild it.

| File | Content | Source |
|---|---|---|
| `cane_cells.csv` | Share of land under cane per 10 km cell, average of 2016-2019 | [Zheng et al. (2022)](https://doi.org/10.6084/m9.figshare.14213909) |
| `chips.csv` | The 200 sampled squares | `scripts/1_sample_chips.py` |
| `cut_share.csv` | Point-in-time cut share for every detector setting | `scripts/3_radar_cut_share.py` |
| `chip_cut_shares.npz` | The same per chip, for the chosen setting | `scripts/3_radar_cut_share.py` |
| `unica.csv` | Published crush per fortnight, with a link for each row | UNICA and Ministry of Agriculture figures, mostly as reported by [NovaCana](https://www.novacana.com) and [Forbes Brasil](https://forbes.com.br) |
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
