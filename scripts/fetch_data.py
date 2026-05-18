"""
fetch_data.py — Download public supply chain datasets.

Data sources used:
  - FRED API: semiconductor industry indicators (free, no key needed for basic series)
  - World Bank / UN Comtrade: trade flow data
  - ASML annual reports: parsed manually and committed to data/raw/
"""
import requests
import pandas as pd
from pathlib import Path

RAW_DIR = Path("data/raw")
RAW_DIR.mkdir(parents=True, exist_ok=True)


def fetch_fred_series(series_id: str, label: str) -> pd.DataFrame:
    """Fetch a time series from FRED (Federal Reserve Economic Data)."""
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()

    df = pd.read_csv(pd.io.common.StringIO(resp.text), parse_dates=["DATE"])
    df.columns = ["date", label]
    df = df[df[label] != "."]
    df[label] = df[label].astype(float)
    return df


def download_all():
    print("Fetching semiconductor industry data from FRED...")

    # Semiconductor manufacturer shipments (monthly, millions of dollars)
    shipments = fetch_fred_series("AISRSNS", "semiconductor_shipments_usd_m")
    shipments.to_csv(RAW_DIR / "semiconductor_shipments.csv", index=False)
    print(f"  Shipments: {len(shipments)} records")

    # ISM Manufacturing PMI
    pmi = fetch_fred_series("NAPM", "pmi")
    pmi.to_csv(RAW_DIR / "pmi.csv", index=False)
    print(f"  PMI: {len(pmi)} records")

    print("Done. Raw data saved to data/raw/")


if __name__ == "__main__":
    download_all()
