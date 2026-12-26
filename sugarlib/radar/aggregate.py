"""
From chip histories to a regional, point-in-time cut share.
"""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import List

import numpy as np
import pandas as pd

from sugarlib.radar.harvest import detect_cuts, fortnight_cut_share, observed_fraction, remove_scene_shocks

LATENCY_DAYS = 2      # time from acquisition to a usable file
MAX_GAP_DAYS = 30     # a longer interval between passes says too little about when a field was cut


def load_chip(path: Path) -> dict:

    """
    Loads one chip saved by ``extract_chip``. The rare gaps are filled with the previous pass.
    """

    with np.load(path) as f:
        chip = {"cane_db": f["cane_db"].astype(np.float32), "reference_db": f["reference_db"].astype(np.float32),
                "dates": pd.DatetimeIndex(f["dates"]), "lon": float(f["lon"]), "lat": float(f["lat"])}
    chip["cane_db"] = pd.DataFrame(chip["cane_db"]).ffill().bfill().to_numpy()

    return chip


def chip_cut_shares(path: Path, schedule: list, drop_db: float, correction: str) -> np.ndarray:

    """
    Point-in-time cut share and coverage of one chip for every (fortnight, decision date).

    ``correction`` says how moisture changes that lower VH everywhere are removed: "none", "land" (the
    change of the surrounding non-cane land) or "cane" (the median change of the cane itself).
    """

    chip = load_chip(path)
    dates = chip["dates"]
    db = remove_scene_shocks(chip["cane_db"], chip["reference_db"]) if correction == "land" \
        else chip["cane_db"]
    cuts = detect_cuts(db, dates, drop_db=drop_db, relative_to_cane=correction == "cane")
    confirmed, candidates = (x.mean(axis=1) for x in cuts)

    max_gap = pd.Timedelta(days=MAX_GAP_DAYS)
    out = np.zeros((len(schedule), 2))
    for i, (fortnight, decision_date) in enumerate(schedule):
        last_usable = decision_date - pd.Timedelta(days=LATENCY_DAYS)
        last = dates.searchsorted(last_usable, side="right") - 1
        recent = dates[max(last - 3, 0):last + 1]
        if last < 8 or last_usable - recent[-1] > max_gap or np.diff(recent).max() > max_gap:
            continue
        out[i] = (fortnight_cut_share(confirmed, candidates, dates, fortnight, last_usable),
                  observed_fraction(fortnight, dates[last]))

    return out


def _chip_task(args) -> np.ndarray:
    return chip_cut_shares(*args)


def all_chip_shares(paths: List[Path], decision_dates: pd.Series, drop_db: float = 2.0,
                    correction: str = "land", workers: int = 4) -> np.ndarray:

    """
    ``chip_cut_shares`` for every chip, shape (chips, fortnights, 2).
    """

    schedule = [(pd.Timestamp(f), pd.Timestamp(d)) for f, d in decision_dates.items()]
    with ProcessPoolExecutor(workers) as pool:
        return np.array(list(pool.map(_chip_task, [(p, schedule, drop_db, correction) for p in paths], chunksize=4)))


def regional_cut_share(values: np.ndarray, index: pd.Index) -> pd.DataFrame:

    """
    Ratio estimate of the regional cut share.

    Chips were drawn with probability proportional to cane area, so every chip has equal weight. Dividing
    summed cuts by summed coverage corrects for days the radar has not seen yet.

    Parameters
    ----------
    values:
        Output of ``all_chip_shares``, or a subset of its chips.
    index:
        Fortnight ends.

    Returns
    -------
    pd.DataFrame
        Columns ``cut_share``, ``cut_share_se`` (sampling error between chips), ``coverage`` and ``chips``.
    """

    share, coverage = values[..., 0], values[..., 1]
    total, count = coverage.sum(axis=0), (coverage > 0).sum(axis=0)
    ratio = np.divide(share.sum(axis=0), total, out=np.full(len(index), np.nan), where=total > 0)
    residual = np.where(coverage > 0, share - ratio * coverage, 0.0)
    error = np.sqrt((residual ** 2).sum(axis=0) * count / np.maximum(count - 1, 1)) / np.maximum(total, 1e-9)

    return pd.DataFrame({"cut_share": ratio, "cut_share_se": error, "coverage": coverage.mean(axis=0),
                         "chips": count}, index=index)
