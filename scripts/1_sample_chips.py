"""Downloads the cane maps and draws the radar chips with probability proportional to cane area."""

from pathlib import Path

from sugarlib.dal.cane_map import cane_area_by_cell, download_maps, sample_chips

ROOT = Path(__file__).resolve().parents[1]
CELL_MHA = (333 * 30) ** 2 / 1e10

if __name__ == "__main__":
    download_maps(ROOT / "data/raw")
    cells = cane_area_by_cell(ROOT / "data/raw")
    cells.round(4).to_csv(ROOT / "data/processed/cane_cells.csv", index=False)
    chips = sample_chips(cells, num_chips=200)
    chips.round(4).to_csv(ROOT / "data/processed/chips.csv", index=False)
    print(f"{cells['cane_share'].sum() * CELL_MHA:.1f} Mha of cane mapped, {len(chips)} chips")
