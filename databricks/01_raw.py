# Databricks notebook source
# MAGIC %md
# MAGIC # 01 Raw layer
# MAGIC
# MAGIC Writes the four raw tables from the seeded generators in this repository. Every value is synthetic; none of it is company data.
# MAGIC
# MAGIC Run the notebooks in order: `01_raw`, `02_staging`, `03_marts`. They expect to sit in the `databricks/` folder of a Git folder clone of the repository, so that the `supply_chain` package one level up can be imported. The `schema` widget sets where the tables go.

# COMMAND ----------

dbutils.widgets.text("schema", "workspace.supply_chain", "Target schema")
schema = dbutils.widgets.get("schema")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {schema}")
spark.sql(f"USE {schema}")

# COMMAND ----------

import os
import sys

# In a Git folder the working directory is the notebook's folder; the package lives one level up.
repo_root = os.path.abspath(os.path.join(os.getcwd(), ".."))
if repo_root not in sys.path:
    sys.path.insert(0, repo_root)

from supply_chain.raw import raw_tables

# COMMAND ----------

for name, frame in raw_tables(seed=42).items():
    spark.createDataFrame(frame).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(name)
    print(f"{name}: {len(frame)} rows")

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT * FROM raw_purchase_orders ORDER BY po_id, ingested_at LIMIT 10
