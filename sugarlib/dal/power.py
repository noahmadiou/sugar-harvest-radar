"""
Electricity from cane mills, from the open data of Brazil's grid operator ONS.

Mills burn the crushed cane (bagasse) and sell the power, so their output shows whether they crush. ONS
publishes hourly generation per plant. Small plants only appear as one thermal total per state (PQU).
"""

import tempfile
import unicodedata
import urllib.request
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

URL = "https://ons-aws-prod-opendata.s3.amazonaws.com/dataset/geracao_usina_2_ho/GERACAO_USINA-2_{}.parquet"
CENTRE_SOUTH = ["SP", "GO", "MG", "MS", "PR", "MT"]
NOT_CANE = ["CONJ. BRACELL"]   # a pulp mill
COLUMNS = ["din_instante", "id_estado", "nom_tipousina", "nom_tipocombustivel", "nom_usina", "ceg", "val_geracao"]


def file_periods(first_year: int, today: pd.Timestamp) -> list:

    """
    ONS keeps one file per year until 2021 and one per month since.
    """

    years = [str(y) for y in range(first_year, 2022)]

    return years + [f"{m:%Y_%m}" for m in pd.date_range("2022-01-01", today, freq="MS")]


def plant_key(name: str, ceg: str) -> str:

    """
    The licence number (CEG) identifies a plant. Groups of plants have none and were renamed in 2026.
    """

    if ceg.startswith("UTE"):
        return ceg
    name = "".join(c for c in unicodedata.normalize("NFD", name) if unicodedata.category(c) != "Mn").upper()
    for old in ("CONJUNTO TERMELETRICO ", "CONJUNTO HIDRAULICO "):
        name = name.replace(old, "CONJ. ")

    return name.replace(" - CARGA GLOBAL", "")


def daily_power(period: str) -> pd.DataFrame:

    """
    Average MW per day of each biomass plant that does not burn wood, and of each state total.
    """

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "generation.parquet"
        urllib.request.urlretrieve(URL.format(period), path)
        parts = []
        for batch in pq.ParquetFile(path).iter_batches(200_000, columns=COLUMNS):
            rows = batch.to_pandas()
            rows = rows[rows["id_estado"].isin(CENTRE_SOUTH) & rows["nom_tipousina"].str.startswith("T")]
            state_total = rows["nom_usina"].str.startswith("PQU")
            biomass = rows["nom_tipocombustivel"].str.contains("iomas") & ~rows["ceg"].str.contains("UTE.FL")
            parts.append(rows[state_total | biomass])

    rows = pd.concat(parts)
    rows["day"] = pd.to_datetime(rows["din_instante"]).dt.normalize()
    rows["mw"] = pd.to_numeric(rows["val_geracao"], errors="coerce")
    names = rows[["nom_usina", "ceg"]].drop_duplicates()
    names["plant"] = [plant_key(n.strip(), c.strip()) for n, c in zip(names["nom_usina"], names["ceg"])]
    rows = rows.merge(names, on=["nom_usina", "ceg"])

    # On a day of a rename both names report. The larger reading is the real one.
    rows = rows[~rows["plant"].isin(NOT_CANE)]
    return rows.groupby(["day", "plant", "nom_usina"])["mw"].mean().groupby(["day", "plant"]).max().unstack()
