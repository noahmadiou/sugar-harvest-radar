"""Downloads the Sentinel-1 VH history of every chip. Safe to interrupt: finished chips are skipped."""

import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from sugarlib.dal.sentinel1 import extract_chip

ROOT = Path(__file__).resolve().parents[1]
START, STOP = "2016-10-01", "2026-12-25"
WORKERS = 10


def run(task: tuple) -> str:

    number, chip = task
    started = time.time()
    status = extract_chip(chip, ROOT / "data/raw", ROOT / f"data/raw/chips/chip_{number:03d}.npz", START, STOP)

    return f"chip {number:03d}: {status} ({time.time() - started:.0f} s)"


if __name__ == "__main__":
    (ROOT / "data/raw/chips").mkdir(parents=True, exist_ok=True)
    chips = pd.read_csv(ROOT / "data/processed/chips.csv")
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else len(chips)
    with ProcessPoolExecutor(WORKERS) as pool:
        for future in as_completed([pool.submit(run, task) for task in list(chips.iterrows())[:limit]]):
            print(future.exception() or future.result(), flush=True)
