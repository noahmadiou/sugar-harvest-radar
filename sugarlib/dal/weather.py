"""
Daily ERA5 rainfall over the cane belt, read from the public Open-Meteo archive on Amazon S3.

Only the few megabytes that cover the cane belt are read from each file.
"""

import numpy as np
import pandas as pd

BUCKET = "openmeteo/data/copernicus_era5/precipitation/"
BLOCK = 4 << 20                 # bytes per request
CHUNK_HOURS = 504               # length of the files after 2021
FIRST_CHUNK = 904               # starts on 23 December 2021
ROWS, COLS = (260, 309), (478, 545)
LATITUDE = np.arange(*ROWS) * 0.25 - 90.0
LONGITUDE = np.arange(*COLS) * 0.25 - 180.0


class BlockReader:

    """
    Serves byte ranges of one S3 file from cached blocks, in the form that ``omfiles`` expects.
    """

    def __init__(self, path: str):
        import fsspec
        self.fs = fsspec.filesystem("s3", anon=True)
        self.length = self.fs.size(path)
        self.path, self.blocks = path, {}

    def size(self, path: str) -> int:
        return self.length

    def _block(self, i: int) -> bytes:
        if i not in self.blocks:
            self.blocks[i] = self.fs.cat_file(self.path, start=i * BLOCK, end=min((i + 1) * BLOCK, self.length))
        return self.blocks[i]

    def cat_file(self, path: str, start: int = 0, end: int = None, **kwargs) -> bytes:
        start, end = start or 0, self.length if end is None else end
        blocks = range(start // BLOCK, (end - 1) // BLOCK + 1)
        return b"".join(self._block(i)[max(start - i * BLOCK, 0):end - i * BLOCK] for i in blocks)


def list_files(first_year: int = 2014) -> list:

    """
    Names of the yearly files until 2021 and of the three-week files after that.
    """

    import fsspec
    names = [f.rsplit("/", 1)[-1] for f in fsspec.filesystem("s3", anon=True).ls(BUCKET, detail=False)]
    chunks = sorted(int(n[6:-3]) for n in names if n.startswith("chunk_"))

    return [f"year_{y}.om" for y in range(first_year, 2022)] + [f"chunk_{i}.om" for i in chunks if i >= FIRST_CHUNK]


def read_file(name: str) -> pd.DataFrame:

    """
    Hourly rainfall in mm of one file, one column per grid cell of the cane belt.
    """

    from omfiles import OmFileReader
    values = OmFileReader.from_fsspec(BlockReader(BUCKET + name), BUCKET + name)[slice(*ROWS), slice(*COLS), :]
    start = pd.Timestamp(f"{name[5:9]}-01-01") if name.startswith("year") \
        else pd.Timestamp("1970-01-01") + pd.Timedelta(hours=CHUNK_HOURS * int(name[6:-3]))
    hours = pd.date_range(start, periods=values.shape[2], freq="h")

    return pd.DataFrame(values.reshape(-1, values.shape[2]).T, index=hours)


def daily_rain(hourly: pd.DataFrame) -> pd.DataFrame:

    """
    Rainfall per local day (UTC-3). Days with fewer than 23 hours are missing.
    """

    day = (hourly.index - pd.Timedelta(hours=3)).normalize()

    return hourly.groupby(day).sum(min_count=23)


def cane_weights(cells: pd.DataFrame) -> np.ndarray:

    """
    Share of the region's cane in each rainfall grid cell.
    """

    row = np.clip(np.rint((cells["lat"] - LATITUDE[0]) * 4).astype(int), 0, len(LATITUDE) - 1)
    col = np.clip(np.rint((cells["lon"] - LONGITUDE[0]) * 4).astype(int), 0, len(LONGITUDE) - 1)
    weights = np.zeros((len(LATITUDE), len(LONGITUDE)))
    np.add.at(weights, (row, col), cells["cane_share"])

    return weights.ravel() / weights.sum()
