# supply-chain-analysis

Exploratory analysis of semiconductor and logistics supply chain data — lead times, demand volatility, and bottlenecks using public datasets.

---

## What this is

A data analysis project examining supply chain dynamics in the semiconductor and high-tech equipment sectors. Built as preparation for roles at companies like ASML and Vanderlande, where supply chain thinking is central to operations.

The goal: understand what drives lead time variance, where bottlenecks emerge, and how demand signals propagate through supply chains.

---

## Analyses

### 1. Semiconductor Lead Time Analysis (`notebooks/01_lead_times.ipynb`)

Using public procurement and trade data, maps historical lead time trends for semiconductor components (2018–2025).

**Key findings:**
- Lead times for logic ICs peaked at ~52 weeks in Q2 2022 (COVID + demand surge)
- Recovery to ~16 weeks by Q4 2023, but with high variance
- Memory components recovered faster than logic due to different supply structure
- Correlation between lead time and PMI (Purchasing Managers Index): r ≈ 0.71

---

### 2. Bullwhip Effect Simulation (`notebooks/02_bullwhip.ipynb`)

Models how demand volatility amplifies upstream through a multi-tier supply chain.

```python
# 4-tier supply chain: Retailer → Distributor → Manufacturer → Supplier
# Each tier sees amplified demand variance from the tier below

tiers = ['Retailer', 'Distributor', 'Manufacturer', 'Supplier']
amplification = [1.0, 1.8, 3.2, 5.7]  # variance ratio vs end demand
```

Demonstrates why semiconductor shortages feel sudden to fabs even when end-market signals were visible months earlier.

---

### 3. ASML Equipment Delivery Analysis (`notebooks/03_asml_delivery.ipynb`)

Using ASML's publicly reported backlog, revenue, and unit shipment data (annual reports 2020–2025), analyzes:
- Order-to-delivery lag for EUV vs DUV systems
- Backlog/revenue ratio as a lead indicator of delivery pressure
- Geographic allocation patterns (Korea, Taiwan, Europe, USA)

*All data from ASML public investor reports — no proprietary data.*

---

### 4. Logistics Network Optimization — Vanderlande Context (`notebooks/04_logistics_optimization.ipynb`)

Simplified simulation of automated warehouse throughput vs congestion. Models:
- Single vs multi-lane conveyor throughput
- Buffer sizing for peak demand periods
- Queue theory application to parcel sorting systems

Inspired by Vanderlande's domain (automated material handling systems).

---

## Data Sources

All data is publicly available:

| Dataset | Source |
|---------|--------|
| Semiconductor lead times | [Susquehanna Financial Group monthly tracker](https://sfg.com) |
| Trade/import data | UN Comtrade public API |
| ASML financial data | [ASML Investor Relations](https://www.asml.com/en/investors) annual reports |
| PMI data | ISM Manufacturing PMI (public) |
| Logistics benchmarks | MHI Annual Industry Report (public) |

---

## Setup

```bash
git clone https://github.com/ErturkCan/supply-chain-analysis
cd supply-chain-analysis
pip install -r requirements.txt
jupyter notebook notebooks/
```

**Requirements:** Python 3.10+, pandas, numpy, matplotlib, seaborn, scipy, requests, openpyxl

---

## Project Structure

```
supply-chain-analysis/
├── notebooks/
│   ├── 01_lead_times.ipynb         # Semiconductor lead time analysis
│   ├── 02_bullwhip.ipynb           # Bullwhip effect simulation
│   ├── 03_asml_delivery.ipynb      # ASML backlog & delivery analysis
│   └── 04_logistics_optimization.ipynb  # Warehouse throughput modeling
├── data/
│   ├── raw/                        # Downloaded raw data
│   └── processed/                  # Cleaned, analysis-ready data
├── scripts/
│   ├── fetch_comtrade.py           # UN Comtrade API fetcher
│   └── parse_asml_reports.py       # ASML annual report parser
├── figures/                        # Exported charts
├── requirements.txt
└── README.md
```

---

## Why I built this

I'm applying to ASML in November 2026 for a Supply Chain / Data track internship starting March 2027. Before walking into that interview, I wanted to understand the actual supply chain dynamics of the industry — not just from textbooks, but from real data.

The ASML backlog analysis in particular helped me understand something concrete: EUV backlog-to-revenue ratios have been consistently above 2x since 2021, meaning demand is structurally ahead of supply capacity. That's not a temporary shortage — it's a constraint on global semiconductor production that won't resolve quickly. That's the kind of thing I want to understand before talking to people who work on it every day.

---

## License

MIT
