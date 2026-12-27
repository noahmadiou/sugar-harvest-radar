"""
Forecasts a figure that is not published yet and writes the forecast down before it comes out.

The design is frozen, see the README. Before each run, add the latest crush to ``unica.csv``, the latest
mill counts to ``mill_counts.csv``, and refresh rain and electricity with scripts 7 and 9. Then for example

    python scripts/8_forecast_next.py 2027-04-15 --decision 2027-04-28 --consensus 17.5

The main forecast uses rain and mill counts. The challenger also uses the electricity of the mills. Both are
logged, and only the main one sets the position.

``--decision`` is the trading day before the report. ``--test`` prints the forecast without logging it.
"""

import argparse
from datetime import datetime, timezone

import pandas as pd

from sugarlib.backtest.engine import trading_signal
from sugarlib.dataset import PROCESSED, ROOT, add_power, build_rain_table
from sugarlib.models.rain import blend_with_consensus, rain_nowcast
from sugarlib.strategy import THRESHOLD

LOG = ROOT / "data/live/forecasts.csv"

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("fortnight", type=pd.Timestamp, help="last day of the fortnight")
    parser.add_argument("--decision", type=pd.Timestamp, required=True)
    parser.add_argument("--consensus", type=float, required=True, help="analyst consensus in Mt")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()

    rain = pd.read_csv(PROCESSED / "rain.csv", parse_dates=["date"])["date"].max()
    if rain < args.fortnight:
        raise SystemExit(f"The rain series ends on {rain.date()}. Run scripts/7_download_rain.py first.")

    table = build_rain_table(args.fortnight, args.decision, args.consensus)
    main = table.join(rain_nowcast(table, use_radar=False, use_mills=True))
    row = main.join(blend_with_consensus(main)).iloc[-1]
    table = add_power(table)
    challenger = table.join(rain_nowcast(table, use_radar=False, use_mills=True, use_power=True))
    other = challenger.join(blend_with_consensus(challenger)).iloc[-1]
    signal = trading_signal(*(pd.Series([row[c]]) for c in ("estimate", "consensus", "sigma")), THRESHOLD)
    entry = pd.DataFrame([{"logged_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
                           "fortnight_end": args.fortnight.date(), "decision_date": args.decision.date(),
                           "consensus": args.consensus, "model": round(row["estimate"], 2),
                           "blend": round(row["blend"], 2), "sigma": round(row["sigma"], 2),
                           "model_power": round(other["estimate"], 2), "blend_power": round(other["blend"], 2),
                           "power_mills": round(other["power_mills"], 2),
                           "power_states": round(other["power_states"], 2),
                           "position": {1: "long", -1: "short"}.get(int(pd.Series(signal).iloc[0]), "none")}])
    print(entry.T.to_string(header=False))
    if not args.test:
        LOG.parent.mkdir(exist_ok=True)
        entry.to_csv(LOG, mode="a", header=not LOG.exists(), index=False)
