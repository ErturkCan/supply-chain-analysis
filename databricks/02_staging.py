# Databricks notebook source
# MAGIC %md
# MAGIC # 02 Staging layer
# MAGIC
# MAGIC Typed, cleaned views over the raw tables. The SQL is the same as `sql/staging/` in the repository, which also runs on DuckDB.

# COMMAND ----------

dbutils.widgets.text("schema", "workspace.supply_chain", "Target schema")
schema = dbutils.widgets.get("schema")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {schema}")
spark.sql(f"USE {schema}")

# COMMAND ----------

# MAGIC %sql
# MAGIC -- One row per purchase order: the latest snapshot, a clean supplier ID and typed dates.
# MAGIC -- Lead time is NULL while an order is still open.
# MAGIC CREATE OR REPLACE VIEW stg_purchase_orders AS
# MAGIC WITH ranked AS (
# MAGIC     SELECT
# MAGIC         po_id,
# MAGIC         UPPER(TRIM(supplier_id)) AS supplier_id,
# MAGIC         CAST(order_date AS DATE) AS order_date,
# MAGIC         CAST(received_date AS DATE) AS received_date,
# MAGIC         CAST(promised_days AS INT) AS promised_days,
# MAGIC         CAST(quantity AS INT) AS quantity,
# MAGIC         ROW_NUMBER() OVER (
# MAGIC             PARTITION BY po_id
# MAGIC             ORDER BY CAST(ingested_at AS TIMESTAMP) DESC
# MAGIC         ) AS snapshot_rank
# MAGIC     FROM raw_purchase_orders
# MAGIC )
# MAGIC
# MAGIC SELECT
# MAGIC     po_id,
# MAGIC     supplier_id,
# MAGIC     order_date,
# MAGIC     received_date,
# MAGIC     promised_days,
# MAGIC     quantity,
# MAGIC     received_date IS NULL AS is_open,
# MAGIC     datediff(received_date, order_date) AS lead_time_days
# MAGIC FROM ranked
# MAGIC WHERE snapshot_rank = 1

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Fictional yearly revenue and backlog, in arbitrary billions.
# MAGIC CREATE OR REPLACE VIEW stg_supplier_financials AS
# MAGIC SELECT
# MAGIC     CAST(year AS INT) AS fiscal_year,
# MAGIC     CAST(revenue_bn AS DOUBLE) AS revenue_bn,
# MAGIC     CAST(backlog_bn AS DOUBLE) AS backlog_bn,
# MAGIC     CAST(advanced_units AS INT) AS advanced_units,
# MAGIC     CAST(standard_units AS INT) AS standard_units
# MAGIC FROM raw_supplier_financials

# COMMAND ----------

# MAGIC %sql
# MAGIC -- One row per tier. Level 0 is the end consumer and has no ordering parameters.
# MAGIC CREATE OR REPLACE VIEW stg_tier_config AS
# MAGIC SELECT
# MAGIC     CAST(tier_level AS INT) AS tier_level,
# MAGIC     tier_name,
# MAGIC     CAST(lead_time AS INT) AS lead_time,
# MAGIC     CAST(amplification AS DOUBLE) AS amplification,
# MAGIC     CAST(initial_inventory AS DOUBLE) AS initial_inventory
# MAGIC FROM raw_tier_config

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Orders placed by each tier per period. Level 0 holds end-consumer demand.
# MAGIC CREATE OR REPLACE VIEW stg_tier_orders AS
# MAGIC SELECT
# MAGIC     CAST(tier_level AS INT) AS tier_level,
# MAGIC     CAST(period AS INT) AS period,
# MAGIC     CAST(order_qty AS DOUBLE) AS order_qty
# MAGIC FROM raw_tier_orders

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 'stg_purchase_orders' AS model, COUNT(*) AS row_count FROM stg_purchase_orders UNION ALL
# MAGIC SELECT 'stg_supplier_financials' AS model, COUNT(*) AS row_count FROM stg_supplier_financials UNION ALL
# MAGIC SELECT 'stg_tier_config' AS model, COUNT(*) AS row_count FROM stg_tier_config UNION ALL
# MAGIC SELECT 'stg_tier_orders' AS model, COUNT(*) AS row_count FROM stg_tier_orders
