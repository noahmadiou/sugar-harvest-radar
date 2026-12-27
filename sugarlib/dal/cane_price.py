"""
Official cane prices of Parana, republished by UDOP in one table: price of the month, average of the season so
far, and the council's forecast of the season average, in R$ per kilogram of ATR.
"""

import io
import re

import pandas as pd
import requests
from pypdf import PdfReader

PARANA_URL = ("https://www.udop.com.br/resources/files/pages/dados-de-mercado/consecana/arquivos/"
              "tabela_consecana_parana.pdf")
MONTHS = dict(Jan=1, Fev=2, Mar=3, Abr=4, Mai=5, Jun=6, Jul=7, Ago=8, Set=9, Out=10, Nov=11, Dez=12)
ROW = re.compile(r"\s*(" + "|".join(MONTHS) + r")(?:/(\d\d))?\*?\s+(\d.*)$")


def parse_rows(text: str) -> pd.DataFrame:

    """
    Reads lines like "Out 0,9416 0,8971 0,9161 100,04 111,73". Only the first month of a year names it.
    """

    rows, year, previous = [], None, 0
    for line in text.split("\n"):
        match = ROW.match(line)
        if not match:
            continue
        month = MONTHS[match[1]]
        if match[2]:
            year = 2000 + int(match[2])
        elif month < previous:
            year += 1
        previous = month
        values = [float(v.replace(",", ".")) for v in re.findall(r"\d+,\d+", match[3])]
        rows.append((pd.Timestamp(year, month, 1), *values[:3]))

    return pd.DataFrame(rows, columns=["month", "price", "season_to_date", "official_forecast"])


def download_open_season() -> pd.DataFrame:

    """
    The first page holds the season in progress and the one before.
    """

    response = requests.get(PARANA_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
    response.raise_for_status()

    return parse_rows(PdfReader(io.BytesIO(response.content)).pages[0].extract_text())
