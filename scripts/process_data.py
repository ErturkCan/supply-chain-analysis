"""Align two CSV time series on calendar month."""

import argparse
from pathlib import Path

import pandas as pd


def merge_monthly_series(left, right, output):
    frames = []
    for path in (left, right):
        frame = pd.read_csv(path, parse_dates=["date"])
        frame["date"] = frame["date"].dt.to_period("M").dt.to_timestamp()
        if frame["date"].duplicated().any():
            raise ValueError(f"Multiple observations in a month: {path}; aggregate explicitly first")
        frames.append(frame)
    merged = pd.merge(*frames, on="date", how="inner", validate="one_to_one").sort_values("date")
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    merged.to_csv(path, index=False)
    return merged


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--left", required=True)
    parser.add_argument("--right", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = merge_monthly_series(args.left, args.right, args.output)
    print(f"Saved {len(result)} aligned months to {args.output}")
