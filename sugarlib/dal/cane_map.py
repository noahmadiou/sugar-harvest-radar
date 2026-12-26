"""
Cane map and sampling frame.

Source: Zheng et al. (2022), "High-resolution map of sugarcane cultivation in Brazil using a
phenology-based method", ESSD 14, https://doi.org/10.6084/m9.figshare.14213909
"""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import requests
from rasterio.enums import Resampling
from rasterio.warp import reproject, transform
from rasterio.windows import Window

MAP_FILES = {2016: 34263836, 2017: 34263848, 2018: 34263776, 2019: 34263785}      # Figshare file numbers
MAP_YEARS = tuple(MAP_FILES)
CELL_PIXELS = 333  # 333 pixels of 30 m, close to 10 km

# Bounding box that separates the Centre-South from the North-East producing region
CENTRE_SOUTH = {"lon_max": -41.0, "lat_max": -12.5}


def map_path(folder: Path, year: int) -> Path:
    return Path(folder) / f"cane_{year}.tif"


def download_maps(folder: Path) -> None:

    """
    Downloads the annual cane maps (about 135 MB each). Existing files are kept.
    """

    Path(folder).mkdir(parents=True, exist_ok=True)
    for year, number in MAP_FILES.items():
        path = map_path(folder, year)
        if path.exists():
            continue
        with requests.get(f"https://ndownloader.figshare.com/files/{number}", stream=True, timeout=60) as response:
            response.raise_for_status()
            with open(path.with_suffix(".part"), "wb") as f:
                for block in response.iter_content(1 << 20):
                    f.write(block)
        path.with_suffix(".part").rename(path)


def _cell_shares(args) -> np.ndarray:

    path, row = args
    with rasterio.open(path) as src:
        cols = src.width // CELL_PIXELS
        strip = src.read(1, window=Window(0, row * CELL_PIXELS, cols * CELL_PIXELS, CELL_PIXELS)) == 1

    return strip.reshape(CELL_PIXELS, cols, CELL_PIXELS).mean(axis=(0, 2))


def cane_area_by_cell(folder: Path, workers: int = 4) -> pd.DataFrame:

    """
    Average cane share of every 10 km cell in the Centre-South over the map years.

    Parameters
    ----------
    folder:
        Folder with the annual cane maps.
    workers:
        Number of processes.

    Returns
    -------
    pd.DataFrame
        Columns ``lon``, ``lat`` (cell centre) and ``cane_share``.
    """

    with rasterio.open(map_path(folder, MAP_YEARS[0])) as src:
        rows, cols, affine, crs = src.height // CELL_PIXELS, src.width // CELL_PIXELS, src.transform, src.crs

    with ProcessPoolExecutor(workers) as pool:
        tasks = [(map_path(folder, y), r) for y in MAP_YEARS for r in range(rows)]
        shares = np.array(list(pool.map(_cell_shares, tasks, chunksize=8)))

    shares = shares.reshape(len(MAP_YEARS), rows, cols).mean(axis=0)
    r, c = np.nonzero(shares > 0.0)
    x, y = affine * ((c + 0.5) * CELL_PIXELS, (r + 0.5) * CELL_PIXELS)
    lon, lat = transform(crs, "EPSG:4326", x, y)
    cells = pd.DataFrame({"lon": lon, "lat": lat, "cane_share": shares[r, c]})

    return cells[(cells["lon"] < CENTRE_SOUTH["lon_max"]) & (cells["lat"] < CENTRE_SOUTH["lat_max"])]


def sample_chips(cells: pd.DataFrame, num_chips: int, min_share: float = 0.05, seed: int = 99) -> pd.DataFrame:

    """
    Systematic sample of cells with probability proportional to cane area.

    Sorting by location before sampling spreads the chips over the region. Because the chance of
    selection is proportional to cane area, a plain average over chips estimates the regional share.
    """

    frame = cells[cells["cane_share"] >= min_share].copy()
    frame["band"] = frame["lat"].round(0)
    frame = frame.sort_values(["band", "lon"]).reset_index(drop=True)
    cumulative = frame["cane_share"].cumsum() / frame["cane_share"].sum()
    points = (np.arange(num_chips) + np.random.default_rng(seed).uniform()) / num_chips
    picked = np.unique(np.searchsorted(cumulative, points))

    return frame.loc[picked, ["lon", "lat", "cane_share"]].reset_index(drop=True)


def cane_fraction_on_grid(folder: Path, affine, crs, shape: tuple) -> np.ndarray:

    """
    Fraction of each target pixel mapped as cane, per map year, shape (years, rows, columns).
    """

    out = np.zeros((len(MAP_YEARS), *shape), dtype=np.float32)
    for i, year in enumerate(MAP_YEARS):
        with rasterio.open(map_path(folder, year)) as src:
            reproject(rasterio.band(src, 1), out[i], dst_transform=affine, dst_crs=crs, resampling=Resampling.average)

    return out
