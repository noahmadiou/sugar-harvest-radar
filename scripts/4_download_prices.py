"""Downloads the front Sugar No. 11 contract and marks the roll days."""

from pathlib import Path

from sugarlib.dal.prices import download_prices, roll_days

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    (ROOT / "data/raw").mkdir(parents=True, exist_ok=True)
    prices = download_prices()
    prices["roll"] = roll_days(prices.index)
    prices.round(4).to_csv(ROOT / "data/raw/prices.csv")
    print(f"{len(prices)} days, {prices.index.min().date()} to {prices.index.max().date()}")
