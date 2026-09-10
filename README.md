# Supply chain experiments

Python notebooks for exploring lead times, ordering behaviour, backlog and queueing. I use small models to understand what changes when demand or capacity changes.

## Notebooks

| Notebook | Inputs and scope |
| --- | --- |
| [Lead times](notebooks/01_lead_times.ipynb) | Seeded synthetic lead times. A plotting exercise, not a reconstruction of industry measurements. |
| [Ordering](notebooks/02_bullwhip.ipynb) | Synthetic demand passed through a simple ordering rule. The model is not calibrated to a real supply chain. |
| [Backlog](notebooks/03_backlog_model.ipynb) | A fictional equipment supplier, showing how revenue and backlog ratios can be plotted. |
| [Parcel sorting](notebooks/04_logistics_optimization.ipynb) | An M/M/c queue simulation with exponential arrivals and service times. |

The notebook inputs are separate from the optional data downloader. None of the notebooks contains internal ASML or other employer data, and their charts should not be cited as company or industry statistics.

## Run

Use Python 3.10 or later:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
jupyter lab
```

Open a notebook in `notebooks/` and run its cells in order. Figures are written to `figures/`. Seeds make the example inputs repeatable.

`scripts/fetch_data.py` is an optional FRED CSV downloader. Choose a series ID after checking its definition and units at the source; the script records the series ID as the value column name. It does not download ASML annual reports or UN Comtrade data.

```bash
python scripts/fetch_data.py --series YOUR_SERIES_ID --output data/raw/series.csv
python scripts/process_data.py --left data/raw/first.csv --right data/raw/second.csv --output data/processed/merged.csv
```

The merge command aligns records on calendar month and rejects multiple observations within a month. The notebooks do not consume the merged file automatically.

```bash
python -m unittest discover -s tests -v
```
