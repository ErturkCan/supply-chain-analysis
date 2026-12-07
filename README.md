# Supply chain experiments

[![Checks](https://github.com/ErturkCan/supply-chain-analysis/actions/workflows/check.yml/badge.svg)](https://github.com/ErturkCan/supply-chain-analysis/actions/workflows/check.yml)

Python notebooks for exploring lead times, ordering behaviour, backlog and queueing. I use small models to understand what changes when demand or capacity changes. The reusable logic sits in a tested package, the tables go through a SQL layer on DuckDB, and the same SQL runs as Databricks notebooks.

## Notebooks

| Notebook | Inputs and scope |
| --- | --- |
| [Lead times](notebooks/01_lead_times.ipynb) | Seeded synthetic purchase orders, read from the SQL marts. A plotting exercise, not a reconstruction of industry measurements. |
| [Ordering](notebooks/02_bullwhip.ipynb) | Synthetic demand passed through a simple ordering rule, with the resulting inventory balance. The model is not calibrated to a real supply chain. |
| [Backlog](notebooks/03_backlog_model.ipynb) | A fictional equipment supplier, showing how revenue, backlog and bookings ratios can be plotted. |
| [Parcel sorting](notebooks/04_logistics_optimization.ipynb) | An M/M/c queue simulation with exponential arrivals and service times, next to the closed-form steady state. |

The notebook inputs are separate from the optional data downloader. None of the notebooks contains internal ASML or other employer data, and their charts should not be cited as company or industry statistics. The same holds for the SQL models and the Databricks notebooks: every table is built from the seeded generators in this repository.

## Package

`supply_chain/` holds the code the notebooks used to define inline:

- `generators.py`: seeded synthetic inputs. Purchase orders follow a chosen lead-time curve and come with deliberate defects (resent snapshots, untidy supplier IDs, open orders) for the staging layer to clean.
- `bullwhip.py`: the multi-tier ordering rule, variance ratios after the warm-up periods, and an inventory balance per tier.
- `backlog.py`: backlog/revenue, implied bookings and book-to-bill.
- `queueing.py`: Erlang B and C, steady-state M/M/c metrics, the smallest lane count for a waiting-time target, and the finite-horizon simulation.
- `raw.py`: the four raw tables the SQL layer loads.

## SQL layer

The models in `sql/` are plain `SELECT` statements written in ANSI and Spark SQL. `python -m pipeline.run` (or `make sql`) loads the raw tables into `data/warehouse/supply_chain.duckdb`, builds every staging and mart model as a table, and runs the checks in `sql/checks/`. Each check returns the rows that break a rule, so the command fails if any check returns rows.

```mermaid
flowchart LR
    gen[supply_chain generators]

    subgraph raw
        raw_purchase_orders
        raw_tier_orders
        raw_tier_config
        raw_supplier_financials
    end

    subgraph staging
        stg_purchase_orders
        stg_tier_orders
        stg_tier_config
        stg_supplier_financials
    end

    subgraph marts
        mart_supplier_lead_times
        mart_monthly_lead_times
        mart_bullwhip_variance
        mart_tier_inventory
        mart_backlog_ratios
    end

    gen --> raw_purchase_orders & raw_tier_orders & raw_tier_config & raw_supplier_financials
    raw_purchase_orders --> stg_purchase_orders
    raw_tier_orders --> stg_tier_orders
    raw_tier_config --> stg_tier_config
    raw_supplier_financials --> stg_supplier_financials
    stg_purchase_orders --> mart_supplier_lead_times & mart_monthly_lead_times
    stg_tier_orders --> mart_bullwhip_variance & mart_tier_inventory
    stg_tier_config --> mart_bullwhip_variance & mart_tier_inventory
    stg_supplier_financials --> mart_backlog_ratios
```

| Model | What it does |
| --- | --- |
| `stg_purchase_orders` | Keeps the latest snapshot per order (`ROW_NUMBER` over `ingested_at`), trims and upper-cases supplier IDs, types the dates and computes the lead time. |
| `mart_supplier_lead_times` | Orders, open orders, mean, p50, p90, spread and on-time rate per supplier. |
| `mart_monthly_lead_times` | The same per supplier and order month. Recent months look fast because their slow orders are still open. |
| `mart_bullwhip_variance` | Order variance per tier relative to end demand and to the tier below, after the warm-up periods. |
| `mart_tier_inventory` | Net inventory, on-hand stock and backorders per tier and period, from cumulative window sums. |
| `mart_backlog_ratios` | Backlog/revenue, implied bookings, book-to-bill and growth per year, using `LAG`. |

One dialect difference needed handling: the models use Spark's two-argument `datediff(end, start)`, and the DuckDB runner defines a session macro with that signature.

![Lead times by order month and supplier](docs/figures/lead_times.png)
*Illustrative: synthetic data. Monthly and per-supplier lead times from the two lead-time marts.*

![Net inventory per tier](docs/figures/tier_inventory.png)
*Illustrative: synthetic data. The ordering rule never looks at stock, so net inventory drifts into backorders.*

## Databricks notebooks

`databricks/` has three notebooks in Databricks source format (`# Databricks notebook source`, `# COMMAND ----------`):

1. `01_raw.py` writes the raw tables with `saveAsTable`, using the generators from this repository.
2. `02_staging.py` creates the staging views in Spark SQL.
3. `03_marts.py` creates the mart tables, runs the data checks, and rebuilds the supplier lead-time mart with the PySpark DataFrame API to reconcile it with the SQL version.

The SQL in the notebooks is identical to the `.sql` files, which a test enforces. To import them into Databricks Free Edition:

1. In the workspace, choose Workspace, then Create, then Git folder, and paste `https://github.com/ErturkCan/supply-chain-analysis`. A Git folder brings in the `supply_chain` package that `01_raw` imports; the `.py` files with the notebook header open as notebooks.
2. Open `databricks/01_raw`, attach serverless compute and run all cells. Then run `02_staging` and `03_marts`.
3. The `schema` widget defaults to `workspace.supply_chain`. Change it if you want the tables in another catalog or schema.

I have not run these notebooks in a Databricks workspace. I ran them locally with PySpark 4.3: `python -m pipeline.spark_local` (or `make spark`) executes the notebooks cell by cell on a local Spark session, with a small stub for `dbutils.widgets` and `CREATE OR REPLACE TABLE` turned into a drop and create because the local catalog writes Parquet rather than Delta. The Spark parity test checks that every mart matches the DuckDB build.

## Tests

`pytest` runs:

- unit tests for the package, including generator determinism, hand-worked ordering and inventory examples, and M/M/1, M/M/2 and Erlang tables against textbook values;
- every mart on hand-sized raw inputs with exact expected values;
- the checks on the full synthetic build, plus a test that they catch injected duplicates, negative stock and missing rows;
- reconciliation of the SQL marts with the Python package;
- the Databricks notebooks against the `.sql` files;
- the existing downloader and merge tests, with the FRED request mocked so no test touches the network;
- Spark parity tests, which run only when the `spark` extra and Java are installed.

CI runs ruff, pytest, the SQL pipeline and headless notebook execution (`nbconvert --execute`) on Python 3.11 and 3.12, and the Spark parity tests in a separate job with Java 17.

![Sorter waits, simulation against closed form](docs/figures/sorter_throughput.png)
*Illustrative: synthetic data. Where rho is below 1 the 480-minute simulation lands close to the closed-form wait. At rho of 1 or more there is no steady state.*

## Run

Use Python 3.11 or later:

```bash
make install          # .venv with the package, notebooks and dev tools
make check            # ruff, pytest, SQL pipeline, notebooks
make install-spark    # optional: pyspark for the Spark tests, needs Java 17 or later
make spark
```

Without `make`, install with `pip install -e ".[dev]"` and run the commands from the Makefile. Open a notebook in `notebooks/` and run its cells in order; figures are written to `figures/`. Seeds make every input repeatable.

`scripts/fetch_data.py` is an optional FRED CSV downloader. Choose a series ID after checking its definition and units at the source; the script records the series ID as the value column name. It does not download ASML annual reports or UN Comtrade data.

```bash
python scripts/fetch_data.py --series YOUR_SERIES_ID --output data/raw/series.csv
python scripts/process_data.py --left data/raw/first.csv --right data/raw/second.csv --output data/processed/merged.csv
```

The merge command aligns records on calendar month and rejects multiple observations within a month. Neither the notebooks nor the SQL layer consume downloaded files.
