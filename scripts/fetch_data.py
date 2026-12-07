"""Download one user-selected FRED series to a dated CSV."""

import argparse
from io import StringIO
from pathlib import Path

import pandas as pd
import requests


def fetch_fred_series(series_id):
    response = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": series_id}, timeout=15)
    response.raise_for_status()
    frame = pd.read_csv(StringIO(response.text))
    if len(frame.columns) != 2 or frame.columns[0] not in ("DATE", "observation_date"):
        raise ValueError("Expected a FRED CSV with a date and one value column")
    frame.columns = ["date", series_id]
    frame["date"] = pd.to_datetime(frame["date"], errors="raise")
    frame[series_id] = pd.to_numeric(frame[series_id], errors="coerce")
    return frame.dropna()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--series", required=True, help="FRED series ID; check its units at the source")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    frame = fetch_fred_series(args.series)
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
    print(f"Saved {len(frame)} observations for {args.series} to {path}")
