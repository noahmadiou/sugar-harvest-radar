"""
Sentinel-1 radiometrically terrain-corrected backscatter from Microsoft Planetary Computer.

The files are cloud-optimised, so only the few tiles that cover a chip are read, at 80 m. Averaging
10 m pixels to 80 m also removes most of the speckle.
"""

import os
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Union

import numpy as np
import pandas as pd
import rasterio
import requests
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.warp import transform
from rasterio.windows import from_bounds

from sugarlib.dal.cane_map import cane_fraction_on_grid

API = "https://planetarycomputer.microsoft.com/api"
COLLECTION = "sentinel-1-rtc"
CHIP_METRES = 10_000
UNIT_METRES = 80

os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("CPL_VSIL_CURL_ALLOWED_EXTENSIONS", ".tiff")
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "4")
os.environ.setdefault("GDAL_HTTP_RETRY_DELAY", "1")
os.environ.setdefault("GDAL_HTTP_TIMEOUT", "40")

_token = {"value": None, "expires": 0.0}


def _get(method: str, url: str, **kwargs) -> dict:

    for attempt in range(5):
        try:
            response = requests.request(method, url, timeout=60, **kwargs)
            response.raise_for_status()
            return response.json()
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)


def access_token() -> str:

    """
    Anonymous read token, renewed every 30 minutes.
    """

    if time.time() > _token["expires"]:
        _token["value"] = _get("GET", f"{API}/sas/v1/token/{COLLECTION}")["token"]
        _token["expires"] = time.time() + 1800

    return _token["value"]


def _projection(properties: dict) -> str:

    # items processed before 2025 store the bare EPSG number
    return properties.get("proj:code") or f"EPSG:{properties['proj:epsg']}"


def list_passes(lon: float, lat: float, start: str, stop: str) -> pd.DataFrame:

    """
    One row per pass over a point, restricted to the most frequent relative orbit.

    A fixed orbit keeps the viewing angle constant, so changes in backscatter come from the ground.
    """

    body = {"collections": [COLLECTION], "intersects": {"type": "Point", "coordinates": [lon, lat]},
            "datetime": f"{start}/{stop}", "limit": 1000}
    items = _get("POST", f"{API}/stac/v1/search", json=body)["features"]
    rows = [{"date": pd.Timestamp(i["properties"]["datetime"]).tz_localize(None).normalize(),
             "orbit": i["properties"]["sat:relative_orbit"], "platform": i["properties"]["platform"].upper(),
             "epsg": _projection(i["properties"]), "href": i["assets"]["vh"]["href"]}
            for i in items if "vh" in i["assets"]]
    if not rows:
        return pd.DataFrame()

    passes = pd.DataFrame(rows)
    orbit = Counter(passes["orbit"]).most_common(1)[0][0]

    return passes[passes["orbit"] == orbit].sort_values("date").drop_duplicates("date").reset_index(drop=True)


def read_chip(href: str, x: float, y: float) -> Union[np.ndarray, None]:

    """
    VH power of one chip centred on (x, y) in the image projection. None if the read fails.
    """

    half, size = CHIP_METRES / 2, CHIP_METRES // UNIT_METRES
    for attempt in range(3):
        try:
            with rasterio.open(f"/vsicurl/{href}?{access_token()}") as src:
                window = from_bounds(x - half, y - half, x + half, y + half, src.transform)
                data = src.read(1, window=window, out_shape=(size, size), boundless=True, fill_value=src.nodata,
                                resampling=Resampling.average).astype(np.float32)
                data[(data == src.nodata) | (data <= 0)] = np.nan
                return data
        except rasterio.errors.RasterioError:
            time.sleep(1 + attempt)

    return None


def extract_chip(chip: pd.Series, cane_folder: Path, out_path: Path, start: str, stop: str,
                 readers: int = 8, max_units: int = 1500) -> str:

    """
    Saves the VH history of the cane units in one chip.

    A unit is an 80 m pixel that is at least 90% cane in three of the four map years.
    """

    if Path(out_path).exists():
        return "cached"

    passes = list_passes(chip["lon"], chip["lat"], start, stop)
    if passes.empty:
        return "no passes"

    epsg = passes["epsg"].mode()[0]
    passes = passes[passes["epsg"] == epsg]
    (x,), (y,) = transform("EPSG:4326", epsg, [chip["lon"]], [chip["lat"]])
    x, y = round(x, -1), round(y, -1)
    size = CHIP_METRES // UNIT_METRES
    grid = from_origin(x - CHIP_METRES / 2, y + CHIP_METRES / 2, UNIT_METRES, UNIT_METRES)
    cane = cane_fraction_on_grid(cane_folder, grid, epsg, (size, size))
    is_cane = (cane >= 0.9).sum(axis=0) >= 3
    is_other = cane.max(axis=0) < 0.05
    if is_cane.sum() < 100 or is_other.sum() < 100:
        return "too little cane or reference land"

    with ThreadPoolExecutor(readers) as pool:
        images = list(pool.map(lambda href: read_chip(href, x, y), passes["href"]))

    # a chip on the edge of the swath is partly empty: keep the units seen on nearly every pass
    readable = [image for image in images if image is not None and np.isfinite(image).any()]
    if len(readable) < 20:
        return "too few readable passes"
    seen = np.mean([np.isfinite(image) for image in readable], axis=0) >= 0.95
    index, is_other = np.flatnonzero(is_cane & seen), is_other & seen
    if len(index) < 100 or is_other.sum() < 100:
        return "too little cane or reference land inside the swath"
    if len(index) > max_units:
        index = np.sort(np.random.default_rng(99).choice(index, max_units, replace=False))

    keep = [i for i, image in enumerate(images)
            if image is not None and np.isfinite(image.ravel()[index]).mean() > 0.98]
    cane_db = np.array([10 * np.log10(images[i].ravel()[index]) for i in keep], dtype=np.float32)
    other_db = np.array([10 * np.log10(np.nanmedian(images[i][is_other])) for i in keep], dtype=np.float32)
    np.savez_compressed(out_path, cane_db=cane_db.astype(np.float16), reference_db=other_db,
                        dates=passes["date"].iloc[keep].to_numpy().astype("datetime64[D]"),
                        platform=passes["platform"].iloc[keep].to_numpy().astype(str),
                        failed=len(images) - len(keep), lon=chip["lon"], lat=chip["lat"])

    return f"{len(keep)}/{len(images)} passes"
