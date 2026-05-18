"""
process_data.py — Clean and merge raw datasets for analysis.
"""
import pandas as pd
from pathlib import Path

RAW_DIR       = Path("data/raw")
PROCESSED_DIR = Path("data/processed")
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def merge_monthly_series():
    shipments = pd.read_csv(RAW_DIR / "semiconductor_shipments.csv", parse_dates=["date"])
    pmi       = pd.read_csv(RAW_DIR / "pmi.csv",                     parse_dates=["date"])

    # Align on month (both are monthly)
    df = pd.merge(shipments, pmi, on="date", how="inner")

    # Month-over-month change in shipments
    df["shipments_mom_pct"] = df["semiconductor_shipments_usd_m"].pct_change() * 100

    # 3-month rolling average of PMI
    df["pmi_3m_avg"] = df["pmi"].rolling(3).mean()

    df = df.dropna()
    df.to_csv(PROCESSED_DIR / "merged_monthly.csv", index=False)
    print(f"Merged dataset: {len(df)} months → data/processed/merged_monthly.csv")
    return df


if __name__ == "__main__":
    merge_monthly_series()
