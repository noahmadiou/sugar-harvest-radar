"""Turns the chip histories into point-in-time cut shares, for each detection threshold."""

from pathlib import Path

import numpy as np
import pandas as pd

from sugarlib.radar.aggregate import all_chip_shares, regional_cut_share

ROOT = Path(__file__).resolve().parents[1]
THRESHOLDS = [1.5, 2.0, 2.5, 3.0, 3.5]
DEFAULT = ("land", 2.0)

if __name__ == "__main__":
    unica = pd.read_csv(ROOT / "data/processed/unica.csv", parse_dates=["fortnight_end", "event_date"])
    events = unica.dropna(subset=["event_date"]).set_index("fortnight_end")["event_date"]
    decision_dates = events - pd.offsets.BDay(1)
    paths = sorted((ROOT / "data/raw/chips").glob("chip_*.npz"))

    tables = []
    for drop_db in THRESHOLDS:
        for correction in ("land", "cane", "none"):
            values = all_chip_shares(paths, decision_dates, drop_db, correction)
            table = regional_cut_share(values, decision_dates.index)
            tables.append(table.assign(drop_db=drop_db, correction=correction).reset_index())
            if (correction, drop_db) == DEFAULT:
                np.savez_compressed(ROOT / "data/processed/chip_cut_shares.npz", values=values.astype(np.float32),
                                    fortnight_end=decision_dates.index.values, chip=[int(p.stem[-3:]) for p in paths])
            print(f"{drop_db} dB, correction: {correction}", flush=True)

    pd.concat(tables).to_csv(ROOT / "data/processed/cut_share.csv", index=False, float_format="%.6f")
