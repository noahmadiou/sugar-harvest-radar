"""Reads one season of detailed radar images for a single chip, used by the animation in 6_make_visuals.py."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from rasterio.transform import from_origin
from rasterio.warp import transform

from sugarlib.dal import sentinel1
from sugarlib.dal.cane_map import cane_fraction_on_grid

ROOT = Path(__file__).resolve().parents[1]
CHIP, START, STOP = 63, "2019-01-20", "2019-12-15"
PIXEL_METRES = 40

if __name__ == "__main__":
    chip = pd.read_csv(ROOT / "data/processed/chips.csv").loc[CHIP]
    passes = sentinel1.list_passes(chip["lon"], chip["lat"], START, STOP)
    epsg = passes["epsg"].mode()[0]
    passes = passes[passes["epsg"] == epsg]
    (x,), (y,) = transform("EPSG:4326", epsg, [chip["lon"]], [chip["lat"]])
    x, y = round(x, -1), round(y, -1)

    sentinel1.UNIT_METRES = PIXEL_METRES
    size, half = sentinel1.CHIP_METRES // PIXEL_METRES, sentinel1.CHIP_METRES / 2
    grid = from_origin(x - half, y + half, PIXEL_METRES, PIXEL_METRES)
    cane = (cane_fraction_on_grid(ROOT / "data/raw", grid, epsg, (size, size)) >= 0.9).sum(axis=0) >= 3
    with ThreadPoolExecutor(8) as pool:
        images = list(pool.map(lambda href: sentinel1.read_chip(href, x, y), passes["href"]))
    keep = [i for i, image in enumerate(images) if image is not None and np.isfinite(image).mean() > 0.98]
    np.savez_compressed(ROOT / "data/raw/film.npz", cane=cane, vh=np.array([images[i] for i in keep], dtype=np.float32),
                        dates=passes["date"].iloc[keep].to_numpy().astype("datetime64[D]"))
    print(f"{len(keep)} images of chip {CHIP}, {cane.mean():.0%} cane")
